"""MongoDB collection constants and document helper utilities."""
from datetime import datetime, timezone
from typing import Any, Dict
from bson import ObjectId

ADMINS_COLLECTION = "admins"
PRODUCTS_COLLECTION = "products"
CATEGORIES_COLLECTION = "categories"
CUSTOMERS_COLLECTION = "customers"
ORDERS_COLLECTION = "orders"
PAYMENTS_COLLECTION = "payments"
INVENTORY_LOGS_COLLECTION = "inventory_logs"
NEWSLETTER_COLLECTION = "newsletter_subscribers"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_object_id(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise ValueError(f"Invalid ObjectId: {value}")
    return ObjectId(value)


def serialize_doc(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Convert MongoDB document ObjectIds and datetimes into JSON-serializable primitives."""
    if doc is None:
        return None
    result: Dict[str, Any] = {}
    for key, value in doc.items():
        out_key = "id" if key == "_id" else key
        if isinstance(value, ObjectId):
            result[out_key] = str(value)
        elif isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(tzinfo=timezone.utc)
            result[out_key] = value.isoformat()
        elif isinstance(value, list):
            result[out_key] = [
                serialize_doc(item) if isinstance(item, dict)
                else str(item) if isinstance(item, ObjectId)
                else item.isoformat() if isinstance(item, datetime)
                else item
                for item in value
            ]
        elif isinstance(value, dict):
            result[out_key] = serialize_doc(value)
        else:
            result[out_key] = value
    return result
