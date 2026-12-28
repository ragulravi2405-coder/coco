from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from app.config import get_settings

_client: Optional[AsyncIOMotorClient] = None
_db: Optional[AsyncIOMotorDatabase] = None


async def connect_to_mongo(mock: Optional[bool] = None) -> AsyncIOMotorDatabase:
    """Initialize MongoDB Atlas connection (or mongomock_motor when testing)."""
    global _client, _db
    settings = get_settings()
    use_mock = settings.USE_MOCK_DB if mock is None else mock

    if use_mock:
        from mongomock_motor import AsyncMongoMockClient

        _client = AsyncMongoMockClient()
        _db = _client[settings.MONGODB_DB_NAME]
    else:
        client_kwargs = {
            "serverSelectionTimeoutMS": 10000,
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

    await ensure_indexes(_db)
    return _db


async def close_mongo_connection() -> None:
    global _client, _db
    if _client is not None:
        _client.close()
    _client = None
    _db = None


def get_database() -> AsyncIOMotorDatabase:
    if _db is None:
        raise RuntimeError("Database has not been initialized. Call connect_to_mongo() first.")
    return _db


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
