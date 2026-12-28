import re
import secrets
from typing import Any, Dict, Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pymongo import ASCENDING, DESCENDING

from app.database import get_database
from app.models.collections import (
    CATEGORIES_COLLECTION,
    INVENTORY_LOGS_COLLECTION,
    PRODUCTS_COLLECTION,
    serialize_doc,
    to_object_id,
    utc_now,
)
from app.schemas.category import CategoryCreate, CategoryUpdate
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.auth_service import get_current_admin
from app.services.cloudinary_service import upload_product_image
from app.utils.validators import calculate_discount_percentage, sanitize_text, slugify

router = APIRouter(prefix="/api/admin", tags=["Admin Products & Categories"])


async def _resolve_category(category_id: Optional[str], category_name: Optional[str]):
    db = get_database()
    now = utc_now()
    if category_id and ObjectId.is_valid(category_id):
        cat = await db[CATEGORIES_COLLECTION].find_one({"_id": ObjectId(category_id)})
        if cat:
            return cat["_id"], cat["name"]

    if category_name and category_name.strip():
        clean_name = sanitize_text(category_name, 80)
        cat = await db[CATEGORIES_COLLECTION].find_one(
            {"name": {"$regex": f"^{re.escape(clean_name)}$", "$options": "i"}}
        )
        if cat:
            return cat["_id"], cat["name"]
        # Auto-create category if admin enters a new category name
        new_cat = {
            "name": clean_name,
            "slug": slugify(clean_name),
            "description": "",
            "image_url": "",
            "display_order": 50,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        res = await db[CATEGORIES_COLLECTION].insert_one(new_cat)
        return res.inserted_id, clean_name

    return None, "General Eco"


@router.get("/products")
async def admin_list_products(
    search: Optional[str] = Query(default=None, max_length=100),
    category: Optional[str] = Query(default=None, max_length=80),
    low_stock_only: bool = Query(default=False),
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    query: Dict[str, Any] = {}
    if search and search.strip():
        escaped = re.escape(search.strip())
        query["$or"] = [
            {"name": {"$regex": escaped, "$options": "i"}},
            {"sku": {"$regex": escaped, "$options": "i"}},
            {"category_name": {"$regex": escaped, "$options": "i"}},
        ]
    if category and category.strip() and category.lower() != "all":
        query["category_name"] = {"$regex": f"^{re.escape(category.strip())}$", "$options": "i"}

    cursor = db[PRODUCTS_COLLECTION].find(query).sort([("created_at", DESCENDING)])
    items = []
    async for doc in cursor:
        item = serialize_doc(doc)
        is_low = int(doc.get("stock_quantity", 0)) <= int(doc.get("low_stock_threshold", 10))
        item["is_low_stock"] = is_low
        if low_stock_only and not is_low:
            continue
        items.append(item)
    return {"items": items, "total": len(items)}


@router.post("/products/upload-image")
async def admin_upload_image(
    file: UploadFile = File(...),
    current_admin=Depends(get_current_admin),
):
    return await upload_product_image(file)


@router.post("/products", status_code=status.HTTP_201_CREATED)
async def admin_create_product(
    payload: ProductCreate,
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    now = utc_now()

    sku_clean = sanitize_text(payload.sku, 64).upper()
    if await db[PRODUCTS_COLLECTION].find_one({"sku": sku_clean}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A product with SKU '{sku_clean}' already exists.",
        )

    clean_name = sanitize_text(payload.name, 160)
    base_slug = slugify(clean_name)
    slug = base_slug
    if await db[PRODUCTS_COLLECTION].find_one({"slug": slug}):
        slug = f"{base_slug}-{secrets.token_hex(2)}"

    cat_id, cat_name = await _resolve_category(payload.category_id, payload.category_name)
    discount_pct = calculate_discount_percentage(payload.original_price, payload.selling_price)

    images = [img.strip() for img in payload.images if img and img.strip()]
    if not images:
        images = ["/assets/images/prod-coconut-scrubber.jpg"]

    doc = {
        "name": clean_name,
        "slug": slug,
        "sku": sku_clean,
        "description": sanitize_text(payload.description, 5000),
        "short_description": sanitize_text(payload.short_description, 300),
        "original_price": round(float(payload.original_price), 2),
        "selling_price": round(float(payload.selling_price), 2),
        "discount_percentage": discount_pct,
        "category_id": cat_id,
        "category_name": cat_name,
        "images": images,
        "stock_quantity": int(payload.stock_quantity),
        "low_stock_threshold": int(payload.low_stock_threshold),
        "is_featured": payload.is_featured,
        "is_bestseller": payload.is_bestseller,
        "is_active": payload.is_active,
        "tags": [sanitize_text(t, 40).lower() for t in payload.tags if t.strip()],
        "created_at": now,
        "updated_at": now,
    }
    res = await db[PRODUCTS_COLLECTION].insert_one(doc)
    doc["_id"] = res.inserted_id

    await db[INVENTORY_LOGS_COLLECTION].insert_one(
        {
            "product_id": res.inserted_id,
            "product_name": clean_name,
            "sku": sku_clean,
            "change_type": "admin_restock",
            "quantity_change": int(payload.stock_quantity),
            "previous_stock": 0,
            "new_stock": int(payload.stock_quantity),
            "reference_id": "INITIAL_CREATE",
            "note": "Initial product stock",
            "created_by": current_admin["username"],
            "created_at": now,
        }
    )

    return {"product": serialize_doc(doc)}


@router.put("/products/{product_id}")
async def admin_update_product(
    product_id: str,
    payload: ProductUpdate,
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    now = utc_now()
    try:
        pid = to_object_id(product_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid product ID.")

    existing = await db[PRODUCTS_COLLECTION].find_one({"_id": pid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    update_fields: Dict[str, Any] = {"updated_at": now}

    if payload.name is not None:
        update_fields["name"] = sanitize_text(payload.name, 160)
    if payload.description is not None:
        update_fields["description"] = sanitize_text(payload.description, 5000)
    if payload.short_description is not None:
        update_fields["short_description"] = sanitize_text(payload.short_description, 300)
    if payload.sku is not None:
        sku_clean = sanitize_text(payload.sku, 64).upper()
        dup = await db[PRODUCTS_COLLECTION].find_one({"sku": sku_clean, "_id": {"$ne": pid}})
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"SKU '{sku_clean}' is already in use.",
            )
        update_fields["sku"] = sku_clean

    orig_price = (
        round(float(payload.original_price), 2)
        if payload.original_price is not None
        else float(existing["original_price"])
    )
    sell_price = (
        round(float(payload.selling_price), 2)
        if payload.selling_price is not None
        else float(existing["selling_price"])
    )
    if sell_price > orig_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selling price cannot exceed original price.",
        )
    update_fields["original_price"] = orig_price
    update_fields["selling_price"] = sell_price
    update_fields["discount_percentage"] = calculate_discount_percentage(orig_price, sell_price)

    if payload.category_id is not None or payload.category_name is not None:
        cat_id, cat_name = await _resolve_category(payload.category_id, payload.category_name)
        update_fields["category_id"] = cat_id
        update_fields["category_name"] = cat_name

    if payload.images is not None:
        cleaned_imgs = [img.strip() for img in payload.images if img and img.strip()]
        if cleaned_imgs:
            update_fields["images"] = cleaned_imgs

    if payload.low_stock_threshold is not None:
        update_fields["low_stock_threshold"] = int(payload.low_stock_threshold)
    if payload.is_featured is not None:
        update_fields["is_featured"] = payload.is_featured
    if payload.is_bestseller is not None:
        update_fields["is_bestseller"] = payload.is_bestseller
    if payload.is_active is not None:
        update_fields["is_active"] = payload.is_active
    if payload.tags is not None:
        update_fields["tags"] = [sanitize_text(t, 40).lower() for t in payload.tags if t.strip()]

    old_stock = int(existing.get("stock_quantity", 0))
    if payload.stock_quantity is not None and int(payload.stock_quantity) != old_stock:
        new_stock = int(payload.stock_quantity)
        update_fields["stock_quantity"] = new_stock
        diff = new_stock - old_stock
        await db[INVENTORY_LOGS_COLLECTION].insert_one(
            {
                "product_id": pid,
                "product_name": update_fields.get("name", existing["name"]),
                "sku": update_fields.get("sku", existing.get("sku", "")),
                "change_type": "admin_restock" if diff > 0 else "admin_adjust",
                "quantity_change": diff,
                "previous_stock": old_stock,
                "new_stock": new_stock,
                "reference_id": "ADMIN_EDIT",
                "note": sanitize_text(payload.stock_note, 200) or "Admin stock adjustment",
                "created_by": current_admin["username"],
                "created_at": now,
            }
        )

    updated = await db[PRODUCTS_COLLECTION].find_one_and_update(
        {"_id": pid},
        {"$set": update_fields},
        return_document=True,
    )
    return {"product": serialize_doc(updated)}


@router.delete("/products/{product_id}")
async def admin_delete_product(
    product_id: str,
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    try:
        pid = to_object_id(product_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid product ID.")

    res = await db[PRODUCTS_COLLECTION].delete_one({"_id": pid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    return {"deleted": True, "id": product_id}


@router.get("/categories")
async def admin_list_categories(current_admin=Depends(get_current_admin)):
    db = get_database()
    cursor = db[CATEGORIES_COLLECTION].find({}).sort([("display_order", ASCENDING), ("name", ASCENDING)])
    return {"items": [serialize_doc(doc) async for doc in cursor]}


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def admin_create_category(
    payload: CategoryCreate,
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    now = utc_now()
    clean_name = sanitize_text(payload.name, 80)
    slug = slugify(clean_name)
    if await db[CATEGORIES_COLLECTION].find_one({"$or": [{"slug": slug}, {"name": clean_name}]}):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category already exists.")

    doc = {
        "name": clean_name,
        "slug": slug,
        "description": sanitize_text(payload.description, 500),
        "image_url": (payload.image_url or "").strip(),
        "display_order": payload.display_order,
        "is_active": payload.is_active,
        "created_at": now,
        "updated_at": now,
    }
    res = await db[CATEGORIES_COLLECTION].insert_one(doc)
    doc["_id"] = res.inserted_id
    return {"category": serialize_doc(doc)}


@router.put("/categories/{category_id}")
async def admin_update_category(
    category_id: str,
    payload: CategoryUpdate,
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    try:
        cid = to_object_id(category_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid category ID.")

    updates: Dict[str, Any] = {"updated_at": utc_now()}
    if payload.name is not None:
        updates["name"] = sanitize_text(payload.name, 80)
        updates["slug"] = slugify(updates["name"])
    if payload.description is not None:
        updates["description"] = sanitize_text(payload.description, 500)
    if payload.image_url is not None:
        updates["image_url"] = payload.image_url.strip()
    if payload.display_order is not None:
        updates["display_order"] = payload.display_order
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active

    updated = await db[CATEGORIES_COLLECTION].find_one_and_update(
        {"_id": cid}, {"$set": updates}, return_document=True
    )
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found.")
    return {"category": serialize_doc(updated)}


@router.get("/inventory-logs")
async def admin_inventory_logs(
    limit: int = Query(default=50, ge=1, le=200),
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    cursor = db[INVENTORY_LOGS_COLLECTION].find({}).sort([("created_at", DESCENDING)]).limit(limit)
    return {"items": [serialize_doc(doc) async for doc in cursor]}
