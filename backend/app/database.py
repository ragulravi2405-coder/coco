import logging
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from app.config import get_settings

logger = logging.getLogger("ecostore.database")

_client: Optional[AsyncIOMotorClient] = None
_db: Optional[AsyncIOMotorDatabase] = None
_db_connected: bool = False
_db_error: Optional[str] = None


async def connect_to_mongo(mock: Optional[bool] = None) -> AsyncIOMotorDatabase:
    """Initialize MongoDB connection (Atlas or local, or mongomock_motor in tests).

    Gracefully logs connection errors instead of crashing Uvicorn startup on Render
    if MongoDB Atlas is temporarily unreachable or not yet configured.
    """
    global _client, _db, _db_connected, _db_error
    settings = get_settings()
    use_mock = settings.USE_MOCK_DB if mock is None else mock

    if use_mock:
        from mongomock_motor import AsyncMongoMockClient

        _client = AsyncMongoMockClient()
        _db = _client[settings.MONGODB_DB_NAME]
        await ensure_indexes(_db)
        _db_connected = True
        _db_error = None
        return _db

    client_kwargs = {
        "serverSelectionTimeoutMS": 5000,
        "connectTimeoutMS": 5000,
        "uuidRepresentation": "standard",
    }
    if settings.MONGODB_URI.startswith("mongodb+srv://"):
        try:
            import certifi

            client_kwargs["tlsCAFile"] = certifi.where()
        except ImportError:
            pass

    _client = AsyncIOMotorClient(settings.MONGODB_URI, **client_kwargs)
    _db = _client[settings.MONGODB_DB_NAME]

    try:
        await _client.admin.command("ping")
        await ensure_indexes(_db)
        _db_connected = True
        _db_error = None
        logger.info("Connected to MongoDB database '%s'.", settings.MONGODB_DB_NAME)
    except Exception as exc:
        _db_connected = False
        _db_error = str(exc)
        logger.error(
            "MongoDB connection failed at startup (%s). "
            "Check MONGODB_URI and Atlas Network Access (0.0.0.0/0).",
            exc,
        )

    return _db


async def close_mongo_connection() -> None:
    global _client, _db, _db_connected, _db_error
    if _client is not None:
        _client.close()
    _client = None
    _db = None
    _db_connected = False
    _db_error = None


def get_database() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("Database has not been initialized. Call connect_to_mongo() first.")
    return _db


def get_db_status() -> dict:
    return {
        "connected": _db_connected,
        "error": _db_error if not _db_connected else None,
    }


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create indexes across all 7 required collections for performance & integrity."""
    # 1. admins
    await db.admins.create_index([("username", ASCENDING)], unique=True)

    # 2. categories
    await db.categories.create_index([("slug", ASCENDING)], unique=True)
    await db.categories.create_index([("name", ASCENDING)], unique=True)

    # 3. products
    await db.products.create_index([("slug", ASCENDING)], unique=True)
    await db.products.create_index([("sku", ASCENDING)], unique=True)
    await db.products.create_index([("category_id", ASCENDING)])
    await db.products.create_index([("is_active", ASCENDING), ("is_featured", ASCENDING)])
    await db.products.create_index([("stock_quantity", ASCENDING)])

    # 4. customers
    await db.customers.create_index([("mobile_number", ASCENDING)], unique=True)
    await db.customers.create_index([("access_token_hash", ASCENDING)])

    # 5. orders
    await db.orders.create_index([("order_number", ASCENDING)], unique=True)
    await db.orders.create_index([("customer_id", ASCENDING), ("created_at", DESCENDING)])
    await db.orders.create_index([("mobile_number", ASCENDING)])
    await db.orders.create_index([("order_status", ASCENDING), ("payment_status", ASCENDING)])
    await db.orders.create_index([("created_at", DESCENDING)])
    await db.orders.create_index([("idempotency_key", ASCENDING)], unique=True, sparse=True)

    # 6. payments
    await db.payments.create_index([("order_id", ASCENDING)])
    await db.payments.create_index([("razorpay_order_id", ASCENDING)], sparse=True)
    await db.payments.create_index([("razorpay_payment_id", ASCENDING)], unique=True, sparse=True)

    # 7. inventory_logs
    await db.inventory_logs.create_index([("product_id", ASCENDING), ("created_at", DESCENDING)])
    await db.inventory_logs.create_index([("created_at", DESCENDING)])
