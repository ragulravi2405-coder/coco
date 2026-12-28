from fastapi import APIRouter
from pymongo import ASCENDING

from app.database import get_database
from app.models.collections import CATEGORIES_COLLECTION, PRODUCTS_COLLECTION, serialize_doc

router = APIRouter(prefix="/api/categories", tags=["Categories"])


@router.get("")
async def list_categories():
    db = get_database()
    cursor = db[CATEGORIES_COLLECTION].find({"is_active": True}).sort(
        [("display_order", ASCENDING), ("name", ASCENDING)]
    )
    categories = []
    async for doc in cursor:
        item = serialize_doc(doc)
        item["product_count"] = await db[PRODUCTS_COLLECTION].count_documents(
            {"is_active": True, "category_name": doc["name"]}
        )
        categories.append(item)
    return {"items": categories}
