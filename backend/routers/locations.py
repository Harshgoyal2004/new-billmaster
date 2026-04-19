from fastapi import APIRouter, Depends, HTTPException
from database import db
from models import State, District, Pincode
from auth import require_roles

router = APIRouter(prefix="/locations", tags=["locations"])


@router.get("/states")
async def get_states():
    return await db.states.find({}, {"_id": 0}).to_list(None)


@router.get("/districts")
async def get_districts(state_id: str):
    return await db.districts.find({"state_id": state_id}, {"_id": 0}).to_list(None)


@router.get("/pincodes")
async def get_pincodes(district_id: str):
    return await db.pincodes.find({"district_id": district_id}, {"_id": 0}).to_list(None)


@router.post("/states")
async def create_state(payload: State, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    existing = await db.states.find_one({"name": payload.name}, {"_id": 0})
    if existing:
        raise HTTPException(400, "State already exists")
    await db.states.insert_one(payload.model_dump())
    return payload


@router.post("/districts")
async def create_district(payload: District, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    await db.districts.insert_one(payload.model_dump())
    return payload


@router.post("/pincodes")
async def create_pincode(payload: Pincode, user=Depends(require_roles("SUPER_ADMIN", "ADMIN"))):
    await db.pincodes.insert_one(payload.model_dump())
    return payload


@router.delete("/states/{state_id}")
async def delete_state(state_id: str, user=Depends(require_roles("SUPER_ADMIN"))):
    result = await db.states.delete_one({"state_id": state_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "State not found")
    return {"deleted": True}


@router.delete("/districts/{district_id}")
async def delete_district(district_id: str, user=Depends(require_roles("SUPER_ADMIN"))):
    result = await db.districts.delete_one({"district_id": district_id})
    if result.deleted_count == 0:
        raise HTTPException(404, "District not found")
    return {"deleted": True}
