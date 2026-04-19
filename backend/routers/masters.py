from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, List
from database import db
from models import (
    SelfCompany, SelfCompanyUpdate,
    Factory, FactoryCreate,
    Party, PartyCreate,
    Mill, MillCreate,
    Truck, TruckCreate,
    Grade, GradeCreate,
    MillGradeLink,
)
from auth import get_current_user, require_roles

router = APIRouter(prefix="/masters", tags=["masters"])


# ─── Self Company ─────────────────────────────────────────────────────────────
@router.get("/self-company")
async def get_self_company(user=Depends(get_current_user)):
    co = await db.self_companies.find_one({}, {"_id": 0})
    return co or {}


@router.put("/self-company")
async def upsert_self_company(payload: SelfCompany, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    existing = await db.self_companies.find_one({}, {"_id": 0})
    if existing:
        await db.self_companies.update_one(
            {"company_id": existing["company_id"]},
            {"$set": payload.model_dump(exclude={"company_id"})},
        )
    else:
        await db.self_companies.insert_one(payload.model_dump())
    return await db.self_companies.find_one({}, {"_id": 0})


# ─── Factories ───────────────────────────────────────────────────────────────
@router.get("/factories")
async def list_factories(user=Depends(get_current_user)):
    return await db.factories.find({}, {"_id": 0}).to_list(None)


@router.post("/factories")
async def create_factory(payload: FactoryCreate, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    obj = Factory(**payload.model_dump())
    await db.factories.insert_one(obj.model_dump())
    return obj


@router.put("/factories/{factory_id}")
async def update_factory(factory_id: str, payload: FactoryCreate, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    result = await db.factories.update_one({"factory_id": factory_id}, {"$set": payload.model_dump()})
    if result.matched_count == 0:
        raise HTTPException(404, "Factory not found")
    return await db.factories.find_one({"factory_id": factory_id}, {"_id": 0})


@router.delete("/factories/{factory_id}")
async def delete_factory(factory_id: str, user=Depends(require_roles("SUPER_ADMIN"))):
    result = await db.factories.delete_one({"factory_id": factory_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Factory not found")
    return {"deleted": True}


# ─── Parties ──────────────────────────────────────────────────────────────────
@router.get("/parties")
async def list_parties(search: Optional[str] = None, user=Depends(get_current_user)):
    if user["role"] == "BROKER":
        linked_ids = user.get("linked_party_ids", [])
        if not linked_ids:
            return []
        query = {"party_id": {"$in": linked_ids}}
        if search:
            query["name"] = {"$regex": search, "$options": "i"}
        return await db.parties.find(query, {"_id": 0}).to_list(None)
    query = {}
    if search:
        query["name"] = {"$regex": search, "$options": "i"}
    return await db.parties.find(query, {"_id": 0}).to_list(None)


@router.post("/parties")
async def create_party(payload: PartyCreate, user=Depends(get_current_user)):
    obj = Party(**payload.model_dump())
    await db.parties.insert_one(obj.model_dump())
    return obj


@router.put("/parties/{party_id}")
async def update_party(party_id: str, payload: PartyCreate, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    result = await db.parties.update_one({"party_id": party_id}, {"$set": payload.model_dump()})
    if result.matched_count == 0:
        raise HTTPException(404, "Party not found")
    return await db.parties.find_one({"party_id": party_id}, {"_id": 0})


@router.delete("/parties/{party_id}")
async def delete_party(party_id: str, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    result = await db.parties.delete_one({"party_id": party_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Party not found")
    return {"deleted": True}


# ─── Mills ────────────────────────────────────────────────────────────────────
@router.get("/mills")
async def list_mills(search: Optional[str] = None, user=Depends(get_current_user)):
    query = {}
    if search:
        query["name"] = {"$regex": search, "$options": "i"}
    return await db.mills.find(query, {"_id": 0}).to_list(None)


@router.post("/mills")
async def create_mill(payload: MillCreate, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    obj = Mill(**payload.model_dump())
    await db.mills.insert_one(obj.model_dump())
    return obj


@router.put("/mills/{mill_id}")
async def update_mill(mill_id: str, payload: MillCreate, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    result = await db.mills.update_one({"mill_id": mill_id}, {"$set": payload.model_dump()})
    if result.matched_count == 0:
        raise HTTPException(404, "Mill not found")
    return await db.mills.find_one({"mill_id": mill_id}, {"_id": 0})


@router.delete("/mills/{mill_id}")
async def delete_mill(mill_id: str, user=Depends(require_roles("SUPER_ADMIN"))):
    result = await db.mills.delete_one({"mill_id": mill_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Mill not found")
    return {"deleted": True}


@router.get("/mills/{mill_id}/grades")
async def get_mill_grades(mill_id: str, user=Depends(get_current_user)):
    links = await db.mill_grades.find({"mill_id": mill_id}, {"_id": 0}).to_list(None)
    grade_ids = [l["grade_id"] for l in links]
    if not grade_ids:
        return []
    grade_docs = await db.grades.find({"grade_id": {"$in": grade_ids}}, {"_id": 0}).to_list(None)
    return grade_docs


@router.put("/mills/{mill_id}/grades")
async def set_mill_grades(mill_id: str, payload: MillGradeLink, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    await db.mill_grades.delete_many({"mill_id": mill_id})
    if payload.grade_ids:
        docs = [{"mill_id": mill_id, "grade_id": gid} for gid in payload.grade_ids]
        await db.mill_grades.insert_many(docs)
    return {"mill_id": mill_id, "grade_ids": payload.grade_ids}


# ─── Trucks ───────────────────────────────────────────────────────────────────
@router.get("/trucks")
async def list_trucks(search: Optional[str] = None, user=Depends(get_current_user)):
    query = {}
    if search:
        query["reg_no"] = {"$regex": search, "$options": "i"}
    return await db.trucks.find(query, {"_id": 0}).to_list(None)


@router.post("/trucks")
async def create_truck(payload: TruckCreate, user=Depends(get_current_user)):
    existing = await db.trucks.find_one({"reg_no": payload.reg_no}, {"_id": 0})
    if existing:
        return existing
    obj = Truck(**payload.model_dump())
    await db.trucks.insert_one(obj.model_dump())
    return obj


@router.put("/trucks/{truck_id}")
async def update_truck(truck_id: str, payload: TruckCreate, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    result = await db.trucks.update_one({"truck_id": truck_id}, {"$set": payload.model_dump()})
    if result.matched_count == 0:
        raise HTTPException(404, "Truck not found")
    return await db.trucks.find_one({"truck_id": truck_id}, {"_id": 0})


@router.delete("/trucks/{truck_id}")
async def delete_truck(truck_id: str, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    result = await db.trucks.delete_one({"truck_id": truck_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Truck not found")
    return {"deleted": True}


# ─── Grades ───────────────────────────────────────────────────────────────────
@router.get("/grades")
async def list_grades(user=Depends(get_current_user)):
    return await db.grades.find({}, {"_id": 0}).to_list(None)


@router.post("/grades")
async def create_grade(payload: GradeCreate, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    obj = Grade(**payload.model_dump())
    await db.grades.insert_one(obj.model_dump())
    return obj


@router.delete("/grades/{grade_id}")
async def delete_grade(grade_id: str, user=Depends(require_roles("SUPER_ADMIN"))):
    result = await db.grades.delete_one({"grade_id": grade_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "Grade not found")
    await db.mill_grades.delete_many({"grade_id": grade_id})
    return {"deleted": True}
