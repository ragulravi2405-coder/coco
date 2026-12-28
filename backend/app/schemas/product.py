from typing import List, Optional
from pydantic import BaseModel, Field, model_validator


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(..., min_length=10, max_length=5000)
    short_description: Optional[str] = Field(default="", max_length=300)
    original_price: float = Field(..., gt=0)
    selling_price: float = Field(..., gt=0)
    category_id: Optional[str] = None
    category_name: Optional[str] = Field(default=None, max_length=80)
    images: List[str] = Field(default_factory=list, max_length=10)
    stock_quantity: int = Field(..., ge=0, le=1000000)
    low_stock_threshold: int = Field(default=10, ge=0, le=10000)
    sku: str = Field(..., min_length=2, max_length=64)
    is_featured: bool = False
    is_bestseller: bool = False
    is_active: bool = True
    tags: List[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_prices(self):
        if self.selling_price > self.original_price:
            raise ValueError("Selling price cannot exceed original price.")
        return self


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = Field(default=None, min_length=10, max_length=5000)
    short_description: Optional[str] = Field(default=None, max_length=300)
    original_price: Optional[float] = Field(default=None, gt=0)
    selling_price: Optional[float] = Field(default=None, gt=0)
    category_id: Optional[str] = None
    category_name: Optional[str] = Field(default=None, max_length=80)
    images: Optional[List[str]] = Field(default=None, max_length=10)
    stock_quantity: Optional[int] = Field(default=None, ge=0, le=1000000)
    low_stock_threshold: Optional[int] = Field(default=None, ge=0, le=10000)
    sku: Optional[str] = Field(default=None, min_length=2, max_length=64)
    is_featured: Optional[bool] = None
    is_bestseller: Optional[bool] = None
    is_active: Optional[bool] = None
    tags: Optional[List[str]] = Field(default=None, max_length=20)
    stock_note: Optional[str] = Field(default="", max_length=200)
