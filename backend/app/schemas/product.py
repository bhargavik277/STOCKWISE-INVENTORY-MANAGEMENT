from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_INT = 2_147_483_647  # PostgreSQL INTEGER upper limit


class ProductBase(BaseModel):
    """Shared product input fields.

    extra="forbid" rejects unknown fields, including quantity_on_hand.
    Stock quantity changes only through stock operations, never through
    ordinary product create or update requests.
    """

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=150)
    sku: str = Field(min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    category_id: int | None = Field(default=None, gt=0)
    supplier_id: int | None = Field(default=None, gt=0)
    unit_price: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2
    )
    reorder_level: int = Field(default=0, ge=0, le=MAX_INT)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Product name is required.")
        return cleaned

    @field_validator("sku")
    @classmethod
    def clean_sku(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("SKU is required.")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("unit_price")
    @classmethod
    def check_price_finite(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("Unit price must be a finite number.")
        return value


class ProductCreate(ProductBase):
    """Input for POST /api/v1/products. quantity_on_hand is not accepted."""


class ProductUpdate(ProductBase):
    """Input for PUT /api/v1/products/{product_id}.

    unit_price and reorder_level are required so a partial request cannot
    reset them to zero by accident. quantity_on_hand is not accepted.
    """

    unit_price: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    reorder_level: int = Field(ge=0, le=MAX_INT)


class ProductRead(BaseModel):
    """Product data returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sku: str
    description: str | None
    category_id: int | None
    supplier_id: int | None
    unit_price: Decimal
    quantity_on_hand: int
    reorder_level: int
    created_at: datetime
    updated_at: datetime


class ProductListRead(BaseModel):
    """Paginated product list."""

    items: list[ProductRead]
    total: int
    page: int
    page_size: int
    pages: int
