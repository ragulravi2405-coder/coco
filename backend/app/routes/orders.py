from fastapi import APIRouter, status

from app.schemas.order import OrderCreateRequest
from app.services.order_service import create_order

router = APIRouter(prefix="/api/orders", tags=["Orders"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def place_order(payload: OrderCreateRequest):
    """Create a guest order (WhatsApp Manual or Razorpay Online Payment)."""
    return await create_order(payload)
