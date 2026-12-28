from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from app.utils.validators import normalize_mobile, validate_pin_code


class ShippingAddress(BaseModel):
    address_line: str = Field(..., min_length=5, max_length=300)
    landmark: Optional[str] = Field(default="", max_length=150)
    city: str = Field(..., min_length=2, max_length=100)
    state: str = Field(..., min_length=2, max_length=100)
    pin_code: str = Field(..., min_length=6, max_length=6)

    @field_validator("pin_code")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return validate_pin_code(v)


class OrderItemInput(BaseModel):
    product_id: str = Field(..., min_length=12, max_length=64)
    quantity: int = Field(..., ge=1, le=100)


class OrderCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=120)
    mobile_number: str = Field(..., min_length=10, max_length=18)
    shipping_address: ShippingAddress
    items: List[OrderItemInput] = Field(..., min_length=1, max_length=50)
    payment_method: Literal["whatsapp_manual", "razorpay"]
    notes: Optional[str] = Field(default="", max_length=500)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    customer_access_token: Optional[str] = Field(default=None, max_length=128)

    @field_validator("mobile_number")
    @classmethod
    def check_mobile(cls, v: str) -> str:
        return normalize_mobile(v)


class AdminOrderStatusUpdate(BaseModel):
    order_status: Literal[
        "pending", "confirmed", "processing", "shipped", "delivered", "cancelled"
    ]
    note: Optional[str] = Field(default="", max_length=300)


class AdminPaymentStatusUpdate(BaseModel):
    payment_status: Literal["pending", "paid", "failed", "refunded"]
    note: Optional[str] = Field(default="", max_length=300)
    transaction_reference: Optional[str] = Field(default="", max_length=120)
