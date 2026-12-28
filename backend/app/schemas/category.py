from typing import Optional
from pydantic import BaseModel, Field


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    description: Optional[str] = Field(default="", max_length=500)
    image_url: Optional[str] = Field(default="", max_length=1000)
    display_order: int = Field(default=0, ge=0, le=9999)
    is_active: bool = True


class CategoryUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=500)
    image_url: Optional[str] = Field(default=None, max_length=1000)
    display_order: Optional[int] = Field(default=None, ge=0, le=9999)
    is_active: Optional[bool] = None
