import re
from typing import Any, Dict, Optional

from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query, status
from pymongo import ASCENDING, DESCENDING

from app.config import get_settings
from app.database import get_database
from app.models.collections import PRODUCTS_COLLECTION, serialize_doc

router = APIRouter(prefix="/api", tags=["Storefront Products"])


@router.get("/store/config")
async def get_store_config():
    """Return safe public storefront configuration (never secrets)."""
    settings = get_settings()
    return {
        "store_name": settings.APP_NAME,
        "currency": settings.CURRENCY,
        "free_shipping_threshold": settings.FREE_SHIPPING_THRESHOLD,
        "flat_shipping_charge": settings.FLAT_SHIPPING_CHARGE,
        "whatsapp_number": settings.WHATSAPP_BUSINESS_NUMBER,
        "razorpay_enabled": settings.razorpay_configured or settings.razorpay_me_configured,
        "razorpay_mode": "api" if settings.razorpay_configured else ("razorpay_me" if settings.razorpay_me_configured else "disabled"),
    }


@router.get("/products")
async def list_products(
    search: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=100),
    featured: Optional[bool] = Query(default=None),
    bestseller: Optional[bool] = Query(default=None),
    discounted: Optional[bool] = Query(default=None),
    in_stock_only: Optional[bool] = Query(default=False),
    sort: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|discount_desc|name_asc)$"),
    limit: int = Query(default=40, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
):
    db = get_database()
    query: Dict[str, Any] = {"is_active": True}

    if search and search.strip():
        escaped = re.escape(search.strip())
        query["$or"] = [
            {"name": {"$regex": escaped, "$options": "i"}},
            {"short_description": {"$regex": escaped, "$options": "i"}},
            {"description": {"$regex": escaped, "$options": "i"}},
            {"category_name": {"$regex": escaped, "$options": "i"}},
            {"tags": {"$regex": escaped, "$options": "i"}},
        ]

    if category and category.strip() and category.lower() != "all":
        cat_val = category.strip()
        if ObjectId.is_valid(cat_val):
            query["category_id"] = ObjectId(cat_val)
        else:
            query["category_name"] = {"$regex": f"^{re.escape(cat_val)}$", "$options": "i"}

    if featured is not None:
        query["is_featured"] = featured
    if bestseller is not None:
        query["is_bestseller"] = bestseller
    if discounted:
        query["discount_percentage"] = {"$gt": 0}
    if in_stock_only:
        query["stock_quantity"] = {"$gt": 0}

    sort_map = {
        "newest": [("created_at", DESCENDING)],
        "price_asc": [("selling_price", ASCENDING)],
        "price_desc": [("selling_price", DESCENDING)],
        "discount_desc": [("discount_percentage", DESCENDING)],
        "name_asc": [("name", ASCENDING)],
    }

    total = await db[PRODUCTS_COLLECTION].count_documents(query)
    cursor = (
        db[PRODUCTS_COLLECTION]
        .find(query)
        .sort(sort_map[sort])
        .skip(skip)
        .limit(limit)
    )
    items = [serialize_doc(doc) async for doc in cursor]
    return {"items": items, "total": total, "limit": limit, "skip": skip}


@router.get("/products/{product_id_or_slug}")
async def get_product_detail(product_id_or_slug: str):
    db = get_database()
    doc = None
    if ObjectId.is_valid(product_id_or_slug):
        doc = await db[PRODUCTS_COLLECTION].find_one(
            {"_id": ObjectId(product_id_or_slug), "is_active": True}
        )
    if not doc:
        doc = await db[PRODUCTS_COLLECTION].find_one(
            {"slug": product_id_or_slug, "is_active": True}
        )
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found.",
        )

    related_query: Dict[str, Any] = {
        "is_active": True,
        "_id": {"$ne": doc["_id"]},
    }
    if doc.get("category_name"):
        related_query["category_name"] = doc["category_name"]

    related_cursor = db[PRODUCTS_COLLECTION].find(related_query).limit(4)
    related = [serialize_doc(r) async for r in related_cursor]

    # If fewer than 4 in same category, backfill with other active products
    if len(related) < 4:
        exclude_ids = [doc["_id"]] + [ObjectId(r["id"]) for r in related]
        extra_cursor = (
            db[PRODUCTS_COLLECTION]
            .find({"is_active": True, "_id": {"$nin": exclude_ids}})
            .limit(4 - len(related))
        )
        related.extend([serialize_doc(r) async for r in extra_cursor])

    return {"product": serialize_doc(doc), "related_products": related}
