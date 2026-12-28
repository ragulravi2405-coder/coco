from typing import Any, Dict

from fastapi import HTTPException, status

from app.config import get_settings
from app.utils.security import verify_razorpay_signature


def create_razorpay_order(amount_inr: float, receipt: str, notes: Dict[str, Any]) -> Dict[str, Any]:
    """Create a Razorpay order on the backend. Never exposes secret keys."""
    settings = get_settings()
    if not settings.razorpay_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Online payment gateway (Razorpay) is not configured yet. "
                "Please set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in .env or use WhatsApp Order."
            ),
        )

    try:
        import razorpay
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Razorpay SDK is not installed on this server. Use Razorpay.me or WhatsApp Order.",
        )

    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    amount_paise = int(round(amount_inr * 100))
    if amount_paise < 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order amount must be at least ₹1.00 for online payment.",
        )

    try:
        rp_order = client.order.create(
            {
                "amount": amount_paise,
                "currency": settings.CURRENCY,
                "receipt": receipt[:40],
                "notes": notes,
                "payment_capture": 1,
            }
        )
        return {
            "razorpay_order_id": rp_order["id"],
            "amount": rp_order["amount"],
            "currency": rp_order["currency"],
            "key_id": settings.RAZORPAY_KEY_ID,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to initialize Razorpay order: {str(exc)}",
        )


def verify_payment_signature(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> bool:
    settings = get_settings()
    if not settings.razorpay_configured:
        return False
    return verify_razorpay_signature(
        razorpay_order_id=razorpay_order_id,
        razorpay_payment_id=razorpay_payment_id,
        razorpay_signature=razorpay_signature,
        secret=settings.RAZORPAY_KEY_SECRET,
    )
