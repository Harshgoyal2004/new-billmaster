from datetime import datetime
from database import db


async def generate_do_number(factory_id: str) -> str:
    """Generate tamper-proof DO number: {SelfCo}-{Group}-{YEAR}-{Unit}-{DDMM}-{SEQ}"""
    company = await db.self_companies.find_one({}, {"_id": 0})
    if not company:
        raise ValueError("No self company configured in settings")

    factory = await db.factories.find_one({"factory_id": factory_id}, {"_id": 0})
    if not factory:
        raise ValueError("Factory not found")

    now = datetime.now()
    year = now.strftime("%Y")
    ddmm = now.strftime("%d%m")

    # Atomic increment sequence
    result = await db.sequences.find_one_and_update(
        {"key": "do_number"},
        {"$inc": {"value": 1}},
        upsert=True,
        return_document=True,
    )
    seq = result["value"]

    do_number = (
        f"{company['short_code']}-{factory['group_code']}-"
        f"{year}-{factory['unit_code']}-{ddmm}-{seq:04d}"
    )
    return do_number
