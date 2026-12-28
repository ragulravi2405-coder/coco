from pydantic import BaseModel, Field


class RazorpayVerifyRequest(BaseModel):
    order_id: str = Field(..., min_length=12, max_length=64)
    razorpay_order_id: str = Field(..., min_length=4, max_length=120)
    razorpay_payment_id: str = Field(..., min_length=4, max_length=120)
    razorpay_signature: str = Field(..., min_length=16, max_length=256)
