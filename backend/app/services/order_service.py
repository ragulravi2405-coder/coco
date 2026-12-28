import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from bson import ObjectId
from fastapi import HTTPException, status

from app.config import get_settings
from app.database import get_database
from app.models.collections import (
    CUSTOMERS_COLLECTION,
    INVENTORY_LOGS_COLLECTION,
    ORDERS_COLLECTION,
    PAYMENTS_COLLECTION,
    PRODUCTS_COLLECTION,
    serialize_doc,
    to_object_id,
    utc_now,
)
from app.schemas.order import OrderCreateRequest
from app.services.razorpay_service import create_razorpay_order
from app.utils.security import (
    generate_customer_access_token,
    hash_customer_token,
    verify_customer_token,
)
from app.utils.validators import sanitize_text
from app.utils.whatsapp import build_whatsapp_order_url


def _generate_order_number() -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    suffix = secrets.token_hex(3).upper()
    return f"ECO-{date_part}-{suffix}"


async def _upsert_customer(
    customer_name: str,
    mobile_number: str,
    shipping_address: Dict[str, Any],
    provided_token: Optional[str],
) -> Tuple[ObjectId, Optional[str]]:
    """Find or create a guest customer by mobile number.

    Returns (customer_id, plain_access_token_if_newly_generated_or_verified).
    If the customer already exists and did not present their valid token,
    we issue a fresh per-order access token stored in order_tokens so their
    existing orders remain protected while they can still view this new order.
    """
    db = get_database()
    now = utc_now()
    existing = await db[CUSTOMERS_COLLECTION].find_one({"mobile_number": mobile_number})

    if existing:
        existing_hash = existing.get("access_token_hash", "")
        if provided_token and verify_customer_token(provided_token, existing_hash):
            await db[CUSTOMERS_COLLECTION].update_one(
                {"_id": existing["_id"]},
                {
                    "$set": {
                        "name": customer_name,
                        "default_address": shipping_address,
                        "updated_at": now,
                    }
                },
            )
            return existing["_id"], provided_token

        # Customer exists, no matching token supplied — do NOT expose old orders with new token;
        # generate a scoped token for this order and add to customer's record only if they had none.
        new_token = generate_customer_access_token()
        new_hash = hash_customer_token(new_token)
        update_fields: Dict[str, Any] = {
            "name": customer_name,
            "default_address": shipping_address,
            "updated_at": now,
        }
        if not existing_hash:
            update_fields["access_token_hash"] = new_hash
        await db[CUSTOMERS_COLLECTION].update_one(
            {"_id": existing["_id"]},
            {"$set": update_fields},
        )
        return existing["_id"], new_token

    new_token = generate_customer_access_token()
    doc = {
        "name": customer_name,
        "mobile_number": mobile_number,
        "access_token_hash": hash_customer_token(new_token),
        "default_address": shipping_address,
        "total_orders": 0,
        "total_spent": 0.0,
        "created_at": now,
        "updated_at": now,
    }
    res = await db[CUSTOMERS_COLLECTION].insert_one(doc)
    return res.inserted_id, new_token


async def create_order(payload: OrderCreateRequest) -> Dict[str, Any]:
    """Validate cart, atomically deduct stock, save order + payment + inventory logs."""
    db = get_database()
    settings = get_settings()
    now = utc_now()

    # 1. Duplicate order submission protection via idempotency_key
    if payload.idempotency_key:
        existing_order = await db[ORDERS_COLLECTION].find_one(
            {"idempotency_key": payload.idempotency_key.strip()}
        )
        if existing_order:
            return {
                "order": serialize_doc(existing_order),
                "duplicate": True,
                "whatsapp_url": existing_order.get("whatsapp_url"),
                "razorpay": existing_order.get("razorpay_checkout"),
                "razorpay_me_url": existing_order.get("razorpay_me_url"),
            }

    # 2. Aggregate duplicate product IDs in the request
    qty_by_pid: Dict[str, int] = {}
    for item in payload.items:
        qty_by_pid[item.product_id] = qty_by_pid.get(item.product_id, 0) + item.quantity

    # 3. Validate & atomically deduct stock for each product (rollback if any fails)
    deducted: List[Tuple[ObjectId, int, Dict[str, Any]]] = []
    item_snapshots: List[Dict[str, Any]] = []

    try:
        for pid_str, qty in qty_by_pid.items():
            try:
                pid = to_object_id(pid_str)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid product ID: {pid_str}",
                )

            # Atomic conditional stock decrement to prevent overselling
            updated_prod = await db[PRODUCTS_COLLECTION].find_one_and_update(
                {
                    "_id": pid,
                    "is_active": True,
                    "stock_quantity": {"$gte": qty},
                },
                {
                    "$inc": {"stock_quantity": -qty},
                    "$set": {"updated_at": now},
                },
                return_document=True,
            )

            if not updated_prod:
                prod_check = await db[PRODUCTS_COLLECTION].find_one({"_id": pid})
                if not prod_check or not prod_check.get("is_active", False):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="One of the selected products is no longer available.",
                    )
                avail = prod_check.get("stock_quantity", 0)
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        f"Insufficient stock for '{prod_check['name']}'. "
                        f"Requested {qty}, only {avail} left in stock."
                    ),
                )

            deducted.append((pid, qty, updated_prod))

            orig_price = float(updated_prod["original_price"])
            unit_price = float(updated_prod["selling_price"])
            line_total = round(unit_price * qty, 2)
            images = updated_prod.get("images") or []
            item_snapshots.append(
                {
                    "product_id": pid,
                    "product_name": updated_prod["name"],
                    "sku": updated_prod.get("sku", ""),
                    "image": images[0] if images else "",
                    "original_price": orig_price,
                    "unit_price": unit_price,
                    "quantity": qty,
                    "line_total": line_total,
                }
            )
    except Exception:
        # Roll back any already-deducted items
        for pid, qty, _ in deducted:
            await db[PRODUCTS_COLLECTION].update_one(
                {"_id": pid},
                {"$inc": {"stock_quantity": qty}},
            )
        raise

    # 4. Calculate totals strictly on the backend (never trust frontend totals)
    mrp_total = round(sum(i["original_price"] * i["quantity"] for i in item_snapshots), 2)
    subtotal = round(sum(i["line_total"] for i in item_snapshots), 2)
    total_discount = round(max(0.0, mrp_total - subtotal), 2)
    shipping_charge = (
        0.0 if subtotal >= settings.FREE_SHIPPING_THRESHOLD else float(settings.FLAT_SHIPPING_CHARGE)
    )
    final_total = round(subtotal + shipping_charge, 2)

    clean_name = sanitize_text(payload.customer_name, 120)
    clean_address = {
        "address_line": sanitize_text(payload.shipping_address.address_line, 300),
        "landmark": sanitize_text(payload.shipping_address.landmark, 150),
        "city": sanitize_text(payload.shipping_address.city, 100),
        "state": sanitize_text(payload.shipping_address.state, 100),
        "pin_code": payload.shipping_address.pin_code,
    }
    clean_notes = sanitize_text(payload.notes, 500)

    customer_id, access_token = await _upsert_customer(
        customer_name=clean_name,
        mobile_number=payload.mobile_number,
        shipping_address=clean_address,
        provided_token=payload.customer_access_token,
    )

    order_number = _generate_order_number()

    razorpay_checkout: Optional[Dict[str, Any]] = None
    razorpay_me_url: Optional[str] = None
    whatsapp_url: Optional[str] = None

    if payload.payment_method == "razorpay":
        if settings.razorpay_configured:
            try:
                razorpay_checkout = create_razorpay_order(
                    amount_inr=final_total,
                    receipt=order_number,
                    notes={
                        "order_number": order_number,
                        "customer_name": clean_name,
                        "mobile_number": payload.mobile_number,
                    },
                )
            except Exception:
                # Roll back deducted stock if Razorpay initialization fails
                for pid, qty, _ in deducted:
                    await db[PRODUCTS_COLLECTION].update_one(
                        {"_id": pid},
                        {"$inc": {"stock_quantity": qty}},
                    )
                raise
        elif settings.razorpay_me_configured:
            # Razorpay.me/@handle requires the exact handle URL (appending /amount returns NOT_FOUND)
            razorpay_me_url = settings.RAZORPAY_ME_URL.strip().rstrip("/")
        else:
            for pid, qty, _ in deducted:
                await db[PRODUCTS_COLLECTION].update_one(
                    {"_id": pid},
                    {"$inc": {"stock_quantity": qty}},
                )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Online payment gateway is not configured yet. Please use WhatsApp Order.",
            )
    else:
        whatsapp_url = build_whatsapp_order_url(
            order_number=order_number,
            customer_name=clean_name,
            mobile_number=payload.mobile_number,
            shipping_address=clean_address,
            items=item_snapshots,
            subtotal=subtotal,
            total_discount=total_discount,
            shipping_charge=shipping_charge,
            final_total=final_total,
        )

    order_doc: Dict[str, Any] = {
        "order_number": order_number,
        "customer_id": customer_id,
        "customer_name": clean_name,
        "mobile_number": payload.mobile_number,
        "order_token_hash": hash_customer_token(access_token) if access_token else "",
        "shipping_address": clean_address,
        "items": item_snapshots,
        "mrp_total": mrp_total,
        "subtotal": subtotal,
        "total_discount": total_discount,
        "shipping_charge": shipping_charge,
        "final_total": final_total,
        "payment_method": payload.payment_method,
        "payment_status": "pending",
        "order_status": "pending",
        "razorpay_order_id": razorpay_checkout["razorpay_order_id"] if razorpay_checkout else None,
        "razorpay_checkout": razorpay_checkout,
        "razorpay_me_url": razorpay_me_url,
        "whatsapp_url": whatsapp_url,
        "notes": clean_notes,
        "status_history": [
            {
                "status": "pending",
                "note": (
                    "Order placed via WhatsApp / Manual Payment"
                    if payload.payment_method == "whatsapp_manual"
                    else "Order created, awaiting Razorpay payment verification"
                ),
                "updated_by": "customer",
                "timestamp": now,
            }
        ],
        "created_at": now,
        "updated_at": now,
    }
    if payload.idempotency_key:
        order_doc["idempotency_key"] = payload.idempotency_key.strip()

    order_res = await db[ORDERS_COLLECTION].insert_one(order_doc)
    order_doc["_id"] = order_res.inserted_id

    # 5. Create initial payment document
    payment_doc = {
        "order_id": order_res.inserted_id,
        "order_number": order_number,
        "payment_method": payload.payment_method,
        "razorpay_order_id": razorpay_checkout["razorpay_order_id"] if razorpay_checkout else None,
        "razorpay_payment_id": None,
        "razorpay_signature": None,
        "amount": final_total,
        "currency": settings.CURRENCY,
        "status": "created",
        "verified_at": None,
        "created_at": now,
        "updated_at": now,
    }
    await db[PAYMENTS_COLLECTION].insert_one(payment_doc)

    # 6. Write inventory_logs for each deducted product
    inv_logs = []
    for pid, qty, updated_prod in deducted:
        new_stock = int(updated_prod["stock_quantity"])
        inv_logs.append(
            {
                "product_id": pid,
                "product_name": updated_prod["name"],
                "sku": updated_prod.get("sku", ""),
                "change_type": "order_deduct",
                "quantity_change": -qty,
                "previous_stock": new_stock + qty,
                "new_stock": new_stock,
                "reference_id": order_number,
                "note": f"Stock deducted for order {order_number}",
                "created_by": "system",
                "created_at": now,
            }
        )
    if inv_logs:
        await db[INVENTORY_LOGS_COLLECTION].insert_many(inv_logs)

    # 7. Update customer total_orders counter
    await db[CUSTOMERS_COLLECTION].update_one(
        {"_id": customer_id},
        {"$inc": {"total_orders": 1}, "$set": {"updated_at": now}},
    )

    serialized = serialize_doc(order_doc)
    serialized.pop("order_token_hash", None)

    return {
        "order": serialized,
        "duplicate": False,
        "customer_access_token": access_token,
        "whatsapp_url": whatsapp_url,
        "razorpay": razorpay_checkout,
        "razorpay_me_url": razorpay_me_url,
    }


async def restore_order_stock(order_doc: Dict[str, Any], actor: str = "admin") -> None:
    """Restore product stock when an order is cancelled."""
    db = get_database()
    now = utc_now()
    for item in order_doc.get("items", []):
        pid = item["product_id"]
        if isinstance(pid, str):
            pid = to_object_id(pid)
        qty = int(item["quantity"])
        updated = await db[PRODUCTS_COLLECTION].find_one_and_update(
            {"_id": pid},
            {"$inc": {"stock_quantity": qty}, "$set": {"updated_at": now}},
            return_document=True,
        )
        if updated:
            new_stock = int(updated["stock_quantity"])
            await db[INVENTORY_LOGS_COLLECTION].insert_one(
                {
                    "product_id": pid,
                    "product_name": updated["name"],
                    "sku": updated.get("sku", ""),
                    "change_type": "order_cancel_restore",
                    "quantity_change": qty,
                    "previous_stock": new_stock - qty,
                    "new_stock": new_stock,
                    "reference_id": order_doc["order_number"],
                    "note": f"Stock restored on cancellation of {order_doc['order_number']}",
                    "created_by": actor,
                    "created_at": now,
                }
            )
