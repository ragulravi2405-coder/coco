import re
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo import DESCENDING

from app.database import get_database
from app.models.collections import (
    CUSTOMERS_COLLECTION,
    ORDERS_COLLECTION,
    serialize_doc,
    to_object_id,
)
from app.services.auth_service import get_current_admin

router = APIRouter(prefix="/api/admin/customers", tags=["Admin Customers"])


@router.get("")
async def admin_list_customers(
    search: Optional[str] = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    query: Dict[str, Any] = {}
    if search and search.strip():
        escaped = re.escape(search.strip())
        query["$or"] = [
            {"name": {"$regex": escaped, "$options": "i"}},
            {"mobile_number": {"$regex": escaped, "$options": "i"}},
        ]

    cursor = db[CUSTOMERS_COLLECTION].find(query).sort([("created_at", DESCENDING)]).limit(limit)
    items = []
    async for doc in cursor:
        c = serialize_doc(doc)
        c.pop("access_token_hash", None)
        items.append(c)

    return {"items": items, "total": len(items)}


@router.get("/{customer_id}/orders")
async def admin_customer_orders(
    customer_id: str,
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    try:
        cid = to_object_id(customer_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid customer ID.")

    customer = await db[CUSTOMERS_COLLECTION].find_one({"_id": cid})
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    cursor = db[ORDERS_COLLECTION].find({"customer_id": cid}).sort([("created_at", DESCENDING)])
    orders = []
    async for o in cursor:
        so = serialize_doc(o)
        so.pop("order_token_hash", None)
        orders.append(so)

    sc = serialize_doc(customer)
    sc.pop("access_token_hash", None)
    return {"customer": sc, "orders": orders}
