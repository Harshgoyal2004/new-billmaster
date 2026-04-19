import os
from motor.motor_asyncio import AsyncIOMotorClient

_mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
_client = AsyncIOMotorClient(_mongo_url)
db = _client[os.environ.get("DB_NAME", "test_database")]
