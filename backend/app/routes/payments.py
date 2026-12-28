from fastapi import APIRouter, HTTPException, status

from app.database import get_database
from app.models.collections import (
    CUSTOMERS_COLLECTION,
    ORDERS_COLLECTION,
    PAYMENTS_COLLECTION,
    serialize_doc,
    to_object_id,
    utc_now,
)
from app.schemas.payment import RazorpayVerifyRequest
from app.services.razorpay_service import verify_payment_signature

router = APIRouter(prefix="/api/payments", tags=["Payments"])


@router.post("/razorpay/verify")
async def verify_razorpay_payment(payload: RazorpayVerifyRequest):
    """Verify Razorpay payment signature strictly on the backend.

    Never trusts frontend payment status. Prevents duplicate payment processing.
    """
    db = get_database()
    now = utc_now()

    try:
        order_oid = to_object_id(payload.order_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid order ID.",
        )

    order = await db[ORDERS_COLLECTION].find_one({"_id": order_oid})
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found.",
        )

    # Prevent duplicate payment processing
    if order.get("payment_status") == "paid":
        return {
            "verified": True,
            "already_verified": True,
            "order": serialize_doc(order),
        }

    existing_payment = await db[PAYMENTS_COLLECTION].find_one(
        {"razorpay_payment_id": payload.razorpay_payment_id}
    )
    if existing_payment and str(existing_payment.get("order_id")) != str(order_oid):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This payment transaction has already been processed for another order.",
        )

    if order.get("razorpay_order_id") != payload.razorpay_order_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Razorpay order ID mismatch.",
        )

    is_valid = verify_payment_signature(
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
    )

    if not is_valid:
        await db[PAYMENTS_COLLECTION].update_one(
            {"order_id": order_oid},
            {
                "$set": {
                    "status": "failed",
                    "updated_at": now,
                }
            },
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment signature verification failed.",
        )

    # Signature verified: mark payment paid and order confirmed
    await db[PAYMENTS_COLLECTION].update_one(
        {"order_id": order_oid},
        {
            "$set": {
                "razorpay_payment_id": payload.razorpay_payment_id,
                "razorpay_signature": payload.razorpay_signature,
                "status": "verified",
                "verified_at": now,
                "updated_at": now,
            }
        },
    )

    updated_order = await db[ORDERS_COLLECTION].find_one_and_update(
        {"_id": order_oid},
        {
            "$set": {
                "payment_status": "paid",
                "order_status": "confirmed" if order.get("order_status") == "pending" else order.get("order_status"),
                "updated_at": now,
            },
            "$push": {
                "status_history": {
                    "status": "confirmed",
                    "note": f"Razorpay payment verified ({payload.razorpay_payment_id})",
                    "updated_by": "razorpay_verification",
                    "timestamp": now,
                }
            },
        },
        return_document=True,
    )

    # Update customer total_spent only after verified payment
    if updated_order and updated_order.get("customer_id"):
        await db[CUSTOMERS_COLLECTION].update_one(
            {"_id": updated_order["customer_id"]},
            {
                "$inc": {"total_spent": float(updated_order.get("final_total", 0.0))},
                "$set": {"updated_at": now},
            },
        )

    result_order = serialize_doc(updated_order)
    result_order.pop("order_token_hash", None)
    return {
        "verified": True,
        "already_verified": False,
        "order": result_order,
    }
