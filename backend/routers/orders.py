import asyncio
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks, Request
from fastapi.responses import Response as FastAPIResponse
from typing import Optional
from datetime import datetime, timezone
from database import db
from models import Order, OrderCreate, OrderUpdate, OrderHistory, OrderStatus, TruckEditRequest
from auth import get_current_user, require_roles
from services.id_generator import generate_do_number
from services.pdf_engine import generate_order_pdf
from services.email_service import (
    send_new_order_email, send_credit_alert_email,
    send_correction_email, send_cancellation_email
)

router = APIRouter(prefix="/orders", tags=["orders"])
logger = logging.getLogger(__name__)


def _strip_sensitive(order: dict, role: str) -> dict:
    """Remove price/bgn fields for BROKER role (deep copy to avoid mutating DB data)."""
    if role != "BROKER":
        return order
    import copy
    safe = copy.deepcopy(order)
    for item in safe.get("items", []):
        item.pop("price", None)
        item.pop("bgn_number", None)
    return safe


def _clear_broker_restricted_fields(items: list) -> list:
    """For BROKER-submitted orders, nullify price/bgn so they aren't accidentally saved."""
    import copy
    cleaned = copy.deepcopy(items)
    for item in cleaned:
        item.price = None
        item.bgn_number = None
    return cleaned


def _build_filter(user: dict, search: Optional[str], status: Optional[str]) -> dict:
    conditions = []

    # Broker scope restriction (MUST be ANDed with other conditions)
    if user["role"] == "BROKER":
        conditions.append({"$or": [
            {"created_by_user_id": user["user_id"]},
            {"assigned_to_broker_id": user["user_id"]},
        ]})

    if status:
        conditions.append({"status": status})

    if search:
        conditions.append({"$or": [
            {"do_number": {"$regex": search, "$options": "i"}},
            {"items.bill_to_name": {"$regex": search, "$options": "i"}},
            {"truck_no": {"$regex": search, "$options": "i"}},
        ]})

    if not conditions:
        return {}
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


async def _get_recipients():
    users = await db.users.find(
        {"role": {"$in": ["SUPER_ADMIN", "ADMIN"]}, "is_active": True},
        {"_id": 0, "email": 1}
    ).to_list(None)
    return [u["email"] for u in users if u.get("email")]


async def _get_super_admin_emails():
    users = await db.users.find(
        {"role": "SUPER_ADMIN", "is_active": True},
        {"_id": 0, "email": 1}
    ).to_list(None)
    return [u["email"] for u in users if u.get("email")]


# ─── List Orders ─────────────────────────────────────────────────────────────
@router.get("/")
async def list_orders(
    search: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, le=200),
    user: dict = Depends(get_current_user),
):
    query = _build_filter(user, search, status)
    orders = await db.orders.find(query, {"_id": 0}).sort("created_at", -1).skip(skip).limit(limit).to_list(None)
    total = await db.orders.count_documents(query)
    safe_orders = [_strip_sensitive(o, user["role"]) for o in orders]
    return {"orders": safe_orders, "total": total}


# ─── Truck Edit Requests — list (must be before /{order_id}) ──────────────────
@router.get("/truck-edit-requests")
async def list_truck_edit_requests(
    status: Optional[str] = Query(None),
    order_id: Optional[str] = Query(None),
    user: dict = Depends(get_current_user),
):
    """List truck edit requests. Admins see all; brokers see only their own."""
    if user["role"] == "BROKER":
        query = {"requested_by_user_id": user["user_id"]}
    else:
        query = {}
    if status:
        query["status"] = status
    if order_id:
        query["order_id"] = order_id
    requests = await db.truck_edit_requests.find(query, {"_id": 0}).sort("requested_at", -1).to_list(None)
    return requests


# ─── Create Order ─────────────────────────────────────────────────────────────
@router.post("/", status_code=201)
async def create_order(payload: OrderCreate, user: dict = Depends(get_current_user)):
    # BROKER cannot set is_credit or price/bgn
    if user["role"] == "BROKER":
        payload.is_credit = False
        for item in payload.items:
            item.price = None
            item.bgn_number = None

    # Enrich factory name
    factory_name = ""
    factory_group = ""
    factory_unit = ""
    if payload.factory_id:
        factory = await db.factories.find_one({"factory_id": payload.factory_id}, {"_id": 0})
        if factory:
            factory_name = factory.get("name", "")
            factory_group = factory.get("group_code", "")
            factory_unit = factory.get("unit_code", "")

    order = Order(
        **payload.model_dump(),
        factory_name=factory_name,
        factory_group_code=factory_group,
        factory_unit_code=factory_unit,
        created_by_user_id=user["user_id"],
        status=OrderStatus.DRAFT,
    )
    await db.orders.insert_one(order.model_dump())
    return _strip_sensitive(order.model_dump(), user["role"])


# ─── Get Single Order ─────────────────────────────────────────────────────────
@router.get("/{order_id}")
async def get_order(order_id: str, user: dict = Depends(get_current_user)):
    order = await db.orders.find_one({"order_id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if user["role"] == "BROKER":
        if order.get("created_by_user_id") != user["user_id"] and order.get("assigned_to_broker_id") != user["user_id"]:
            raise HTTPException(403, "Access denied")
    return _strip_sensitive(order, user["role"])


# ─── Update Order ─────────────────────────────────────────────────────────────
@router.put("/{order_id}")
async def update_order(order_id: str, payload: OrderUpdate, bg: BackgroundTasks, user: dict = Depends(get_current_user)):
    order = await db.orders.find_one({"order_id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if user["role"] == "BROKER":
        if order.get("created_by_user_id") != user["user_id"]:
            raise HTTPException(403, "Cannot edit this order")
        if order["status"] not in ["DRAFT"]:
            raise HTTPException(400, "Broker can only edit DRAFT orders")

    # Save snapshot to history
    history = OrderHistory(
        order_id=order_id,
        snapshot={k: v for k, v in order.items()},
        action="UPDATE",
        changed_by_user_id=user["user_id"],
    )
    await db.order_history.insert_one(history.model_dump())

    # Determine new status
    was_final = order["status"] in ["FINAL", "MODIFIED"]
    new_status = "MODIFIED" if was_final else order["status"]
    new_revision = order.get("revision_count", 0) + (1 if was_final else 0)

    # Enrich factory name
    factory_name = order.get("factory_name", "")
    factory_group = order.get("factory_group_code", "")
    factory_unit = order.get("factory_unit_code", "")
    if payload.factory_id:
        factory = await db.factories.find_one({"factory_id": payload.factory_id}, {"_id": 0})
        if factory:
            factory_name = factory.get("name", "")
            factory_group = factory.get("group_code", "")
            factory_unit = factory.get("unit_code", "")

    update_data = payload.model_dump()
    update_data.update({
        "status": new_status,
        "revision_count": new_revision,
        "factory_name": factory_name,
        "factory_group_code": factory_group,
        "factory_unit_code": factory_unit,
    })
    if user["role"] == "BROKER":
        update_data.pop("is_credit", None)

    await db.orders.update_one({"order_id": order_id}, {"$set": update_data})
    updated = await db.orders.find_one({"order_id": order_id}, {"_id": 0})

    # If was FINAL, send correction email
    if was_final:
        company = await db.self_companies.find_one({}, {"_id": 0}) or {}
        pdf_bytes = generate_order_pdf(updated, company, show_price=True)
        recipients = await _get_recipients()
        try:
            bg.add_task(send_correction_email, updated, recipients, pdf_bytes)
        except Exception as e:
            logger.warning("Correction email task failed: %s", e)

    return _strip_sensitive(updated, user["role"])


# ─── Finalize Order ───────────────────────────────────────────────────────────
@router.post("/{order_id}/finalize")
async def finalize_order(order_id: str, bg: BackgroundTasks, user: dict = Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    order = await db.orders.find_one({"order_id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if order["status"] == "CANCELLED":
        raise HTTPException(400, "Cannot finalize a cancelled order")
    if order["status"] == "FINAL":
        raise HTTPException(400, "Order is already finalized")

    factory_id = order.get("factory_id")
    if not factory_id:
        raise HTTPException(400, "Factory must be set before finalizing")

    do_number = await generate_do_number(factory_id)
    now_iso = datetime.now(timezone.utc).isoformat()

    await db.orders.update_one(
        {"order_id": order_id},
        {"$set": {"status": "FINAL", "do_number": do_number, "finalized_at": now_iso}},
    )
    updated = await db.orders.find_one({"order_id": order_id}, {"_id": 0})

    company = await db.self_companies.find_one({}, {"_id": 0}) or {}
    pdf_bytes = generate_order_pdf(updated, company, show_price=True)
    recipients = await _get_recipients()
    try:
        bg.add_task(send_new_order_email, updated, recipients, pdf_bytes)
    except Exception as e:
        logger.warning("Email task scheduling failed: %s", e)

    if order.get("is_credit"):
        sa_emails = await _get_super_admin_emails()
        creator = await db.users.find_one({"user_id": order.get("created_by_user_id", "")}, {"_id": 0})
        creator_name = creator.get("name", "Unknown") if creator else "Unknown"
        try:
            bg.add_task(send_credit_alert_email, updated, sa_emails, creator_name)
        except Exception as e:
            logger.warning("Credit alert email task failed: %s", e)

    return _strip_sensitive(updated, user["role"])


# ─── Cancel Order ─────────────────────────────────────────────────────────────
@router.post("/{order_id}/cancel")
async def cancel_order(order_id: str, bg: BackgroundTasks, user: dict = Depends(get_current_user)):
    order = await db.orders.find_one({"order_id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if order["status"] == "CANCELLED":
        raise HTTPException(400, "Already cancelled")

    # Role-based access: Brokers can cancel only their own DRAFT orders
    if user["role"] == "BROKER":
        if order.get("created_by_user_id") != user["user_id"]:
            raise HTTPException(403, "Access denied")
        if order["status"] != "DRAFT":
            raise HTTPException(400, "Brokers can only cancel their own DRAFT orders")
    elif user["role"] not in ["SUPER_ADMIN", "ADMIN"]:
        raise HTTPException(403, "Access denied")

    history = OrderHistory(
        order_id=order_id,
        snapshot={k: v for k, v in order.items()},
        action="CANCEL",
        changed_by_user_id=user["user_id"],
    )
    await db.order_history.insert_one(history.model_dump())
    await db.orders.update_one({"order_id": order_id}, {"$set": {"status": "CANCELLED"}})

    updated = await db.orders.find_one({"order_id": order_id}, {"_id": 0})
    recipients = await _get_recipients()
    try:
        bg.add_task(send_cancellation_email, updated, recipients, user.get("name", "Admin"))
    except Exception as e:
        logger.warning("Cancellation email task failed: %s", e)

    return {"status": "CANCELLED", "order_id": order_id}


# ─── Download PDF ─────────────────────────────────────────────────────────────
@router.get("/{order_id}/pdf")
async def download_pdf(order_id: str, request: Request, t: Optional[str] = None):
    """Serve PDF. Accepts Bearer token in header OR ?t= query param (for direct browser navigation)."""
    # Resolve session token from header OR query param
    session_token = request.cookies.get("session_token")
    if not session_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            session_token = auth_header[7:]
    if not session_token and t:
        session_token = t

    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    from datetime import datetime, timezone
    session = await db.user_sessions.find_one({"session_token": session_token}, {"_id": 0})
    if not session:
        raise HTTPException(status_code=401, detail="Invalid session")

    expires_at = session.get("expires_at")
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at and expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")

    user = await db.users.find_one({"user_id": session["user_id"]}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    order = await db.orders.find_one({"order_id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if user["role"] == "BROKER":
        if order.get("created_by_user_id") != user["user_id"] and order.get("assigned_to_broker_id") != user["user_id"]:
            raise HTTPException(403, "Access denied")

    show_price = user["role"] != "BROKER"
    company = await db.self_companies.find_one({}, {"_id": 0}) or {}
    pdf_bytes = generate_order_pdf(order, company, show_price=show_price)
    do_num = (order.get("do_number", order_id) or order_id).replace("/", "-")

    return FastAPIResponse(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="DO_{do_num}.pdf"'},
    )


# ─── Get Order History ─────────────────────────────────────────────────────────
@router.get("/{order_id}/history")
async def get_order_history(order_id: str, user: dict = Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    history = await db.order_history.find({"order_id": order_id}, {"_id": 0}).sort("changed_at", -1).to_list(None)
    return history


# ─── Assign to Broker ─────────────────────────────────────────────────────────
@router.patch("/{order_id}/assign")
async def assign_to_broker(
    order_id: str,
    payload: dict,
    user: dict = Depends(require_roles("SUPER_ADMIN", "ADMIN")),
):
    broker_id = payload.get("broker_id")
    result = await db.orders.update_one(
        {"order_id": order_id}, {"$set": {"assigned_to_broker_id": broker_id}}
    )
    if result.matched_count == 0:
        raise HTTPException(404, "Order not found")
    return {"order_id": order_id, "assigned_to_broker_id": broker_id}


# ─── Truck Edit Requests ──────────────────────────────────────────────────────
@router.get("/{order_id}/truck-edit-requests")
async def get_order_truck_edit_requests(order_id: str, user: dict = Depends(get_current_user)):
    """Get truck edit requests for a specific order."""
    query = {"order_id": order_id}
    if user["role"] == "BROKER":
        query["requested_by_user_id"] = user["user_id"]
    requests = await db.truck_edit_requests.find(query, {"_id": 0}).sort("requested_at", -1).to_list(None)
    return requests


@router.post("/{order_id}/request-truck-edit")
async def request_truck_edit(
    order_id: str,
    payload: dict,
    user: dict = Depends(get_current_user),
):
    """Broker submits a request to change the truck number on a finalized order."""
    if user["role"] != "BROKER":
        raise HTTPException(403, "Only brokers can submit truck edit requests")
    order = await db.orders.find_one({"order_id": order_id}, {"_id": 0})
    if not order:
        raise HTTPException(404, "Order not found")
    if order.get("created_by_user_id") != user["user_id"] and order.get("assigned_to_broker_id") != user["user_id"]:
        raise HTTPException(403, "Access denied")
    if order["status"] not in ["FINAL", "MODIFIED"]:
        raise HTTPException(400, "Truck edit requests can only be made on finalized orders")
    existing = await db.truck_edit_requests.find_one({"order_id": order_id, "status": "PENDING"}, {"_id": 0})
    if existing:
        raise HTTPException(400, "A pending truck edit request already exists for this order")
    new_truck_no = (payload.get("new_truck_no") or "").strip()
    if not new_truck_no:
        raise HTTPException(400, "New truck number is required")
    req = TruckEditRequest(
        order_id=order_id,
        do_number=order.get("do_number"),
        requested_by_user_id=user["user_id"],
        requested_by_name=user.get("name", ""),
        current_truck_no=order.get("truck_no", ""),
        new_truck_no=new_truck_no,
        new_truck_id=payload.get("new_truck_id"),
        reason=payload.get("reason", ""),
    )
    await db.truck_edit_requests.insert_one(req.model_dump())
    return {k: v for k, v in req.model_dump().items()}


@router.post("/{order_id}/approve-truck-edit/{request_id}")
async def approve_truck_edit(
    order_id: str,
    request_id: str,
    user: dict = Depends(require_roles("SUPER_ADMIN", "ADMIN")),
):
    req = await db.truck_edit_requests.find_one({"request_id": request_id, "order_id": order_id}, {"_id": 0})
    if not req:
        raise HTTPException(404, "Request not found")
    if req["status"] != "PENDING":
        raise HTTPException(400, "Request is not pending")
    now = datetime.now(timezone.utc).isoformat()
    update_data = {"truck_no": req["new_truck_no"]}
    if req.get("new_truck_id"):
        update_data["truck_id"] = req["new_truck_id"]
    await db.orders.update_one({"order_id": order_id}, {"$set": update_data})
    await db.truck_edit_requests.update_one(
        {"request_id": request_id},
        {"$set": {"status": "APPROVED", "resolved_at": now, "resolved_by_user_id": user["user_id"]}},
    )
    return {"status": "APPROVED", "order_id": order_id, "request_id": request_id}


@router.post("/{order_id}/reject-truck-edit/{request_id}")
async def reject_truck_edit(
    order_id: str,
    request_id: str,
    user: dict = Depends(require_roles("SUPER_ADMIN", "ADMIN")),
):
    req = await db.truck_edit_requests.find_one({"request_id": request_id, "order_id": order_id}, {"_id": 0})
    if not req:
        raise HTTPException(404, "Request not found")
    if req["status"] != "PENDING":
        raise HTTPException(400, "Request is not pending")
    now = datetime.now(timezone.utc).isoformat()
    await db.truck_edit_requests.update_one(
        {"request_id": request_id},
        {"$set": {"status": "REJECTED", "resolved_at": now, "resolved_by_user_id": user["user_id"]}},
    )
    return {"status": "REJECTED", "order_id": order_id, "request_id": request_id}

