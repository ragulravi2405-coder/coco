import re
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pymongo import DESCENDING

from app.database import get_database
from app.models.collections import (
    CUSTOMERS_COLLECTION,
    ORDERS_COLLECTION,
    PAYMENTS_COLLECTION,
    serialize_doc,
    to_object_id,
    utc_now,
)
from app.schemas.order import AdminOrderStatusUpdate, AdminPaymentStatusUpdate
from app.services.auth_service import get_current_admin
from app.services.order_service import restore_order_stock
from app.utils.validators import sanitize_text

router = APIRouter(prefix="/api/admin/orders", tags=["Admin Orders"])


@router.get("")
async def admin_list_orders(
    search: Optional[str] = Query(default=None, max_length=100),
    order_status: Optional[str] = Query(default=None),
    payment_status: Optional[str] = Query(default=None),
    payment_method: Optional[str] = Query(default=None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    skip: int = Query(default=0, ge=0),
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    query: Dict[str, Any] = {}

    if search and search.strip():
        escaped = re.escape(search.strip())
        query["$or"] = [
            {"order_number": {"$regex": escaped, "$options": "i"}},
            {"customer_name": {"$regex": escaped, "$options": "i"}},
            {"mobile_number": {"$regex": escaped, "$options": "i"}},
        ]

    if order_status and order_status != "all":
        query["order_status"] = order_status
    if payment_status and payment_status != "all":
        query["payment_status"] = payment_status
    if payment_method and payment_method != "all":
        query["payment_method"] = payment_method

    date_filter: Dict[str, Any] = {}
    if date_from:
        try:
            dt_from = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc)
            date_filter["$gte"] = dt_from
        except ValueError:
            pass
    if date_to:
        try:
            dt_to = datetime.fromisoformat(date_to).replace(
                hour=23, minute=59, second=59, tzinfo=timezone.utc
            )
            date_filter["$lte"] = dt_to
        except ValueError:
            pass
    if date_filter:
        query["created_at"] = date_filter

    total = await db[ORDERS_COLLECTION].count_documents(query)
    cursor = (
        db[ORDERS_COLLECTION]
        .find(query)
        .sort([("created_at", DESCENDING)])
        .skip(skip)
        .limit(limit)
    )
    items = []
    async for doc in cursor:
        s = serialize_doc(doc)
        s.pop("order_token_hash", None)
        items.append(s)

    return {"items": items, "total": total}


@router.get("/{order_id}")
async def admin_get_order(order_id: str, current_admin=Depends(get_current_admin)):
    db = get_database()
    try:
        oid = to_object_id(order_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid order ID.")

    order = await db[ORDERS_COLLECTION].find_one({"_id": oid})
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    payment = await db[PAYMENTS_COLLECTION].find_one({"order_id": oid})
    result = serialize_doc(order)
    result.pop("order_token_hash", None)
    return {"order": result, "payment": serialize_doc(payment) if payment else None}


@router.patch("/{order_id}/status")
async def admin_update_order_status(
    order_id: str,
    payload: AdminOrderStatusUpdate,
    current_admin=Depends(get_current_admin),
):
    db = get_database()
    now = utc_now()
    try:
        oid = to_object_id(order_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid order ID.")

    order = await db[ORDERS_COLLECTION].find_one({"_id": oid})
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    prev_status = order.get("order_status")
    new_status = payload.order_status

    if prev_status == "cancelled" and new_status != "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cancelled orders cannot be reopened once stock has been restored.",
        )

    # If transitioning into cancelled, restore product stock safely
    if new_status == "cancelled" and prev_status != "cancelled":
        await restore_order_stock(order, actor=current_admin["username"])

    clean_note = sanitize_text(payload.note, 300) or f"Status changed from {prev_status} to {new_status}"

    updated = await db[ORDERS_COLLECTION].find_one_and_update(
        {"_id": oid},
        {
            "$set": {"order_status": new_status, "updated_at": now},
            "$push": {
                "status_history": {
                    "status": new_status,
                    "note": clean_note,
                    "updated_by": current_admin["username"],
                    "timestamp": now,
                }
            },
        },
        return_document=True,
    )
    res = serialize_doc(updated)
    res.pop("order_token_hash", None)
    return {"order": res}


@router.patch("/{order_id}/payment-status")
async def admin_update_payment_status(
    order_id: str,
    payload: AdminPaymentStatusUpdate,
    current_admin=Depends(get_current_admin),
):
    """Allow admin to manually verify WhatsApp / bank transfer payments or mark refunds."""
    db = get_database()
    now = utc_now()
    try:
        oid = to_object_id(order_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid order ID.")

    order = await db[ORDERS_COLLECTION].find_one({"_id": oid})
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    prev_pay_status = order.get("payment_status", "pending")
    new_pay_status = payload.payment_status
    clean_note = sanitize_text(payload.note, 300)
    tx_ref = sanitize_text(payload.transaction_reference, 120)

    payment_update: Dict[str, Any] = {
        "status": "manual_verified" if new_pay_status == "paid" else new_pay_status,
        "updated_at": now,
    }
    if new_pay_status == "paid":
        payment_update["verified_at"] = now
    if tx_ref:
        payment_update["manual_reference"] = tx_ref
    if clean_note:
        payment_update["admin_note"] = clean_note

    await db[PAYMENTS_COLLECTION].update_one(
        {"order_id": oid},
        {"$set": payment_update},
    )

    order_set: Dict[str, Any] = {"payment_status": new_pay_status, "updated_at": now}
    if new_pay_status == "paid" and order.get("order_status") == "pending":
        order_set["order_status"] = "confirmed"

    updated = await db[ORDERS_COLLECTION].find_one_and_update(
        {"_id": oid},
        {
            "$set": order_set,
            "$push": {
                "status_history": {
                    "status": order_set.get("order_status", order.get("order_status")),
                    "note": (
                        f"Payment marked {new_pay_status} by {current_admin['username']}"
                        + (f" ({tx_ref})" if tx_ref else "")
                        + (f" — {clean_note}" if clean_note else "")
                    ),
                    "updated_by": current_admin["username"],
                    "timestamp": now,
                }
            },
        },
        return_document=True,
    )

    # Adjust customer total_spent when transitioning to/from paid
    if order.get("customer_id"):
        order_total = float(order.get("final_total", 0.0))
        if prev_pay_status != "paid" and new_pay_status == "paid":
            await db[CUSTOMERS_COLLECTION].update_one(
                {"_id": order["customer_id"]},
                {"$inc": {"total_spent": order_total}, "$set": {"updated_at": now}},
            )
        elif prev_pay_status == "paid" and new_pay_status in ("refunded", "failed"):
            await db[CUSTOMERS_COLLECTION].update_one(
                {"_id": order["customer_id"]},
                {"$inc": {"total_spent": -order_total}, "$set": {"updated_at": now}},
            )

    res = serialize_doc(updated)
    res.pop("order_token_hash", None)
    return {"order": res}
