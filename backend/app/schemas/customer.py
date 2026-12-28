from typing import Optional
from pydantic import BaseModel, Field, field_validator

from app.utils.validators import normalize_mobile


class CustomerProfileLookupRequest(BaseModel):
    """Requires a valid customer access token (or order_number + access_token).
    Never exposes order history using mobile number alone.
    """
    access_token: str = Field(..., min_length=8, max_length=128)
    mobile_number: Optional[str] = Field(default=None, max_length=18)
    order_number: Optional[str] = Field(default=None, max_length=64)

    @field_validator("mobile_number")
    @classmethod
    def check_mobile(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return normalize_mobile(v)


class NewsletterSubscribeRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=160)
