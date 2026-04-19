from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

from fastapi import FastAPI, APIRouter
import os
import logging
import uuid
from datetime import datetime, timezone

# DB must be imported AFTER load_dotenv
from database import db

# Routers
from auth import router as auth_router, _hash_password
from routers.locations import router as locations_router
from routers.masters import router as masters_router
from routers.orders import router as orders_router

app = FastAPI(title="BillMaster Cloud ERP", version="1.0.0")

import re

_CORS_ORIGINS_ENV = os.environ.get("CORS_ORIGINS", "")
_EXTRA_ORIGINS = set(o.strip() for o in _CORS_ORIGINS_ENV.split(",") if o.strip())

ALLOWED_ORIGIN_PATTERN = re.compile(r"http://localhost(:\d+)?$")


def _is_origin_allowed(origin: str) -> bool:
    if origin in _EXTRA_ORIGINS:
        return True
    return bool(ALLOWED_ORIGIN_PATTERN.match(origin))


class SmartCORSMiddleware:
    """Custom CORS middleware that reflects Origin for credentialed requests."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            origin = headers.get(b"origin", b"").decode("utf-8")

            async def send_with_cors(message):
                if message["type"] == "http.response.start":
                    cors_headers = []
                    if origin and _is_origin_allowed(origin):
                        cors_headers = [
                            (b"access-control-allow-origin", origin.encode()),
                            (b"access-control-allow-credentials", b"true"),
                            (b"access-control-allow-methods", b"GET, POST, PUT, DELETE, OPTIONS, PATCH, HEAD"),
                            (b"access-control-allow-headers", b"Authorization, Content-Type, Accept, Origin"),
                            (b"access-control-max-age", b"600"),
                        ]
                    elif not origin:
                        cors_headers = [
                            (b"access-control-allow-origin", b"*"),
                        ]
                    new_headers = [(k, v) for k, v in message.get("headers", [])
                                   if k.lower() not in (b"access-control-allow-origin",
                                                        b"access-control-allow-credentials",
                                                        b"access-control-allow-methods",
                                                        b"access-control-allow-headers")]
                    new_headers.extend(cors_headers)
                    message = {**message, "headers": new_headers}
                await send(message)

            # Handle preflight
            if scope["method"] == "OPTIONS" if "method" in scope else False:
                from starlette.responses import Response
                resp = Response(status_code=204)
                await resp(scope, receive, send_with_cors)
                return

            await self.app(scope, receive, send_with_cors)
        else:
            await self.app(scope, receive, send)


app.add_middleware(SmartCORSMiddleware)

api_router = APIRouter(prefix="/api")


@api_router.get("/health")
async def health_check() -> dict:
    return {"status": "ok", "service": "BillMaster Cloud ERP"}


api_router.include_router(auth_router)
api_router.include_router(locations_router)
api_router.include_router(masters_router)
api_router.include_router(orders_router)

app.include_router(api_router)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
logger = logging.getLogger(__name__)


# ─── Seed Data ────────────────────────────────────────────────────────────────
STATES_SEED = ["Delhi", "Haryana", "Punjab", "UP", "Rajasthan"]

DISTRICTS_SEED = {
    "Delhi": ["Central Delhi", "East Delhi", "New Delhi", "North Delhi", "South Delhi"],
    "Haryana": ["Gurugram", "Faridabad", "Hisar", "Rohtak", "Panipat"],
    "Punjab": ["Ludhiana", "Amritsar", "Jalandhar", "Patiala", "Bathinda"],
    "UP": ["Noida", "Lucknow", "Agra", "Kanpur", "Varanasi", "Saharanpur", "Meerut"],
    "Rajasthan": ["Jaipur", "Jodhpur", "Udaipur", "Kota", "Ajmer"],
}

PINCODES_SEED = {
    "Gurugram": ["122001", "122002", "122003"],
    "Faridabad": ["121001", "121002"],
    "New Delhi": ["110001", "110002", "110003"],
    "Noida": ["201301", "201302", "201303"],
    "Lucknow": ["226001", "226002"],
    "Jaipur": ["302001", "302002"],
    "Ludhiana": ["141001", "141002"],
    "Amritsar": ["143001", "143002"],
}


async def seed_data() -> None:
    await _seed_locations()
    await _seed_self_company()
    await _seed_factory()
    await _seed_grades()
    await _seed_parties()
    await _seed_mills()
    await _seed_trucks()
    await _seed_do_sequence()


async def _seed_locations() -> None:
    """Seed states, districts, pincodes if not present."""
    if await db.states.count_documents({}) != 0:
        return
    for state_name in STATES_SEED:
        state_id = str(uuid.uuid4())
        await db.states.insert_one({"state_id": state_id, "name": state_name})
        districts = DISTRICTS_SEED.get(state_name, [])
        for dist_name in districts:
            dist_id = str(uuid.uuid4())
            await db.districts.insert_one({"district_id": dist_id, "name": dist_name, "state_id": state_id})
            for pin_code in PINCODES_SEED.get(dist_name, []):
                await db.pincodes.insert_one({
                    "pincode_id": str(uuid.uuid4()),
                    "code": pin_code,
                    "district_id": dist_id,
                })
    logger.info("Seeded states, districts, pincodes")


async def _seed_self_company() -> None:
    if await db.self_companies.count_documents({}) != 0:
        return
    await db.self_companies.insert_one({
        "company_id": str(uuid.uuid4()),
        "name": "IPS Logistics Pvt Ltd",
        "address": "Plot No. 45, Industrial Area, Phase-2, New Delhi - 110020",
        "gst": "07AABCI1234F1Z5",
        "short_code": "IPS",
    })
    logger.info("Seeded self company")


async def _seed_factory() -> None:
    if await db.factories.count_documents({}) != 0:
        return
    await db.factories.insert_one({
        "factory_id": str(uuid.uuid4()),
        "name": "Bharat Heavy Lines - Gurgaon Unit",
        "address": "Sector 32, Gurugram, Haryana - 122001",
        "group_code": "BHL",
        "unit_code": "GNG",
    })
    logger.info("Seeded factory")


async def _seed_grades() -> None:
    if await db.grades.count_documents({}) != 0:
        return
    grades = ["M30", "S30", "M20", "S20", "OPC53", "PPC", "PSC", "SRC"]
    for g in grades:
        await db.grades.insert_one({"grade_id": str(uuid.uuid4()), "name": g})
    logger.info("Seeded grades")


async def _seed_parties() -> None:
    if await db.parties.count_documents({}) != 0:
        return
    demo_parties = [
        {"name": "Sharma Constructions Pvt Ltd", "address": "B-45, Sector 14, Gurugram, Haryana - 122001", "gst": "06AAACS1234A1Z5"},
        {"name": "Verma Infrastructure", "address": "12, Civil Lines, Noida, UP - 201301", "gst": "09AAAVR9876B1Z3"},
        {"name": "Delhi Development Corp", "address": "Connaught Place, New Delhi - 110001", "gst": "07AADCD5678C2Z1"},
    ]
    for p in demo_parties:
        await db.parties.insert_one({"party_id": str(uuid.uuid4()), **p})
    logger.info("Seeded demo parties")


async def _seed_mills() -> None:
    if await db.mills.count_documents({}) != 0:
        return
    demo_mills = [
        {"name": "Ambuja Cement - Gurugram", "address": "NH-48, Gurugram", "gst": "06AABCA1234D1Z5"},
        {"name": "ACC Cement - Noida Plant", "address": "Sector 62, Noida", "gst": "09AACCA5678E1Z2"},
        {"name": "UltraTech - Delhi Unit", "address": "Rohtak Road, Delhi", "gst": "07AADBU9876F1Z3"},
    ]
    grade_ids = [g["grade_id"] async for g in db.grades.find({}, {"_id": 0, "grade_id": 1})]
    for m in demo_mills:
        mill_id = str(uuid.uuid4())
        await db.mills.insert_one({"mill_id": mill_id, **m, "linked_party_id": None})
        for gid in grade_ids[:2]:
            await db.mill_grades.insert_one({"mill_id": mill_id, "grade_id": gid})
    logger.info("Seeded demo mills with grades")


async def _seed_trucks() -> None:
    if await db.trucks.count_documents({}) != 0:
        return
    demo_trucks = [
        {"reg_no": "HR26AK1234", "driver_name": "Ramesh Kumar"},
        {"reg_no": "DL1CA5678", "driver_name": "Suresh Singh"},
        {"reg_no": "UP32CD9012", "driver_name": "Mahesh Gupta"},
    ]
    for t in demo_trucks:
        await db.trucks.insert_one({"truck_id": str(uuid.uuid4()), **t})
    logger.info("Seeded demo trucks")


async def _seed_do_sequence() -> None:
    if not await db.sequences.find_one({"key": "do_number"}):
        await db.sequences.insert_one({"key": "do_number", "value": 0})
        logger.info("Initialized DO number sequence")


@app.on_event("startup")
async def startup_event():
    await seed_data()
    await _seed_test_users()


async def _seed_test_users() -> None:
    """Seed default users for all 3 roles if they don't exist yet."""
    test_users = [
        {"email": "superadmin@123", "name": "Super Admin", "role": "SUPER_ADMIN"},
        {"email": "admin@123",      "name": "Admin User",  "role": "ADMIN"},
        {"email": "broker@123",     "name": "Broker User", "role": "BROKER"},
    ]
    for u in test_users:
        if await db.users.find_one({"email": u["email"]}):
            continue
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        await db.users.insert_one({
            "user_id":       user_id,
            "email":         u["email"],
            "name":          u["name"],
            "picture":       "",
            "role":          u["role"],
            "is_active":     True,
            "created_at":    datetime.now(timezone.utc).isoformat(),
            "password_hash": _hash_password("password"),
        })
    logger.info("Seeded default test users")


@app.on_event("shutdown")
async def shutdown_event():
    from database import _client
    _client.close()
