from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timezone
from enum import Enum
import uuid


def new_id() -> str:
    return str(uuid.uuid4())


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Role(str, Enum):
    SUPER_ADMIN = "SUPER_ADMIN"
    ADMIN = "ADMIN"
    BROKER = "BROKER"


class OrderStatus(str, Enum):
    DRAFT = "DRAFT"
    FINAL = "FINAL"
    MODIFIED = "MODIFIED"
    CANCELLED = "CANCELLED"


# ─── Auth ───────────────────────────────────────────────────────────────────
class User(BaseModel):
    user_id: str = Field(default_factory=new_id)
    email: str
    name: str
    picture: str = ""
    role: Role = Role.BROKER
    is_active: bool = True
    created_at: str = Field(default_factory=now_iso)
    linked_party_ids: List[str] = []


class UserRoleUpdate(BaseModel):
    role: Role


class UserCreate(BaseModel):
    email: str
    name: str = ""
    role: Role = Role.BROKER
    password: Optional[str] = None


class UserLogin(BaseModel):
    email: str
    password: str


# ─── Locations ──────────────────────────────────────────────────────────────
class State(BaseModel):
    state_id: str = Field(default_factory=new_id)
    name: str


class District(BaseModel):
    district_id: str = Field(default_factory=new_id)
    name: str
    state_id: str


class Pincode(BaseModel):
    pincode_id: str = Field(default_factory=new_id)
    code: str
    district_id: str


# ─── Masters ─────────────────────────────────────────────────────────────────
class SelfCompany(BaseModel):
    company_id: str = Field(default_factory=new_id)
    name: str
    address: str = ""
    gst: str = ""
    short_code: str


class SelfCompanyUpdate(BaseModel):
    name: Optional[str] = None
    address: Optional[str] = None
    gst: Optional[str] = None
    short_code: Optional[str] = None


class Factory(BaseModel):
    factory_id: str = Field(default_factory=new_id)
    name: str
    address: str = ""
    group_code: str
    unit_code: str


class FactoryCreate(BaseModel):
    name: str
    address: str = ""
    group_code: str
    unit_code: str


class Party(BaseModel):
    party_id: str = Field(default_factory=new_id)
    name: str
    address: str = ""
    gst: str = ""


class PartyCreate(BaseModel):
    name: str
    address: str = ""
    gst: str = ""


class Mill(BaseModel):
    mill_id: str = Field(default_factory=new_id)
    name: str
    address: str = ""
    gst: str = ""
    linked_party_id: Optional[str] = None


class MillCreate(BaseModel):
    name: str
    address: str = ""
    gst: str = ""
    linked_party_id: Optional[str] = None


class Truck(BaseModel):
    truck_id: str = Field(default_factory=new_id)
    reg_no: str
    driver_name: str = ""


class TruckCreate(BaseModel):
    reg_no: str
    driver_name: str = ""


class Grade(BaseModel):
    grade_id: str = Field(default_factory=new_id)
    name: str


class GradeCreate(BaseModel):
    name: str


class MillGradeLink(BaseModel):
    grade_ids: List[str]


# ─── Orders ──────────────────────────────────────────────────────────────────
class OrderItem(BaseModel):
    item_id: str = Field(default_factory=new_id)
    mill_id: str = ""
    mill_name: str = ""
    grade_id: str = ""
    grade_name: str = ""
    quantity: float = 0.0
    price: Optional[float] = None
    bgn_number: Optional[str] = None
    # Per-item Bill To / Ship To (overrides order-level defaults when provided)
    bill_to_name: Optional[str] = None
    bill_to_address: Optional[str] = None
    bill_to_gst: Optional[str] = None
    ship_to_name: Optional[str] = None
    ship_to_address: Optional[str] = None
    ship_to_gst: Optional[str] = None


class OrderCreate(BaseModel):
    sell_order_flag: bool = True
    is_credit: bool = False
    factory_id: Optional[str] = None
    bill_to_party_id: Optional[str] = None
    bill_to_name: str = ""
    bill_to_address: str = ""
    bill_to_gst: str = ""
    ship_to_name: str = ""
    ship_to_address: str = ""
    ship_to_gst: str = ""
    ship_to_state_id: Optional[str] = None
    ship_to_district_id: Optional[str] = None
    ship_to_pincode_id: Optional[str] = None
    ship_to_state_name: str = ""
    ship_to_district_name: str = ""
    ship_to_pincode_code: str = ""
    truck_id: Optional[str] = None
    truck_no: str = ""
    driver_name: str = ""
    items: List[OrderItem] = []
    assigned_to_broker_id: Optional[str] = None


class OrderUpdate(OrderCreate):
    pass


class Order(BaseModel):
    order_id: str = Field(default_factory=new_id)
    do_number: Optional[str] = None
    status: OrderStatus = OrderStatus.DRAFT
    sell_order_flag: bool = True
    is_credit: bool = False
    factory_id: Optional[str] = None
    factory_name: str = ""
    factory_group_code: str = ""
    factory_unit_code: str = ""
    bill_to_party_id: Optional[str] = None
    bill_to_name: str = ""
    bill_to_address: str = ""
    bill_to_gst: str = ""
    ship_to_name: str = ""
    ship_to_address: str = ""
    ship_to_gst: str = ""
    ship_to_state_id: Optional[str] = None
    ship_to_district_id: Optional[str] = None
    ship_to_pincode_id: Optional[str] = None
    ship_to_state_name: str = ""
    ship_to_district_name: str = ""
    ship_to_pincode_code: str = ""
    truck_id: Optional[str] = None
    truck_no: str = ""
    driver_name: str = ""
    items: List[OrderItem] = []
    created_by_user_id: str = ""
    assigned_to_broker_id: Optional[str] = None
    revision_count: int = 0
    created_at: str = Field(default_factory=now_iso)
    finalized_at: Optional[str] = None


class OrderHistory(BaseModel):
    history_id: str = Field(default_factory=new_id)
    order_id: str
    snapshot: dict
    action: str
    changed_by_user_id: str
    changed_at: str = Field(default_factory=now_iso)


class TruckEditRequest(BaseModel):
    request_id: str = Field(default_factory=new_id)
    order_id: str
    do_number: Optional[str] = None
    requested_by_user_id: str
    requested_by_name: str = ""
    current_truck_no: str = ""
    new_truck_no: str
    new_truck_id: Optional[str] = None
    reason: str = ""
    status: str = "PENDING"  # PENDING | APPROVED | REJECTED
    requested_at: str = Field(default_factory=now_iso)
    resolved_at: Optional[str] = None
    resolved_by_user_id: Optional[str] = None
