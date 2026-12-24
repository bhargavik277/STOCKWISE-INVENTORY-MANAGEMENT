from datetime import datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from app.models.stock_movement import MovementType

MAX_INT = 2_147_483_647  # PostgreSQL INTEGER upper limit


class StockChangeRequest(BaseModel):
    """Shared input for stock-in and stock-out operations."""

    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=MAX_INT)
    reference_number: str | None = Field(default=None, max_length=100)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("reference_number", "notes")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class StockInRequest(StockChangeRequest):
    """Input for POST /api/v1/stock/in."""


class StockOutRequest(StockChangeRequest):
    """Input for POST /api/v1/stock/out."""


class MovementProductRead(BaseModel):
    """Product summary shown with a stock movement."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sku: str


class MovementCreatorRead(BaseModel):
    """Safe user summary shown with a stock movement. No email or secret fields."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str


class StockMovementRead(BaseModel):
    """One immutable stock movement."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product: MovementProductRead
    movement_type: MovementType
    quantity: int
    reference_number: str | None
    notes: str | None = Field(
        validation_alias=AliasChoices("notes", "note")
    )
    created_by: int
    created_by_user: MovementCreatorRead
    created_at: datetime


class StockMovementListRead(BaseModel):
    """Paginated stock movement history."""

    items: list[StockMovementRead]
    total: int
    page: int
    page_size: int
    pages: int


class LowStockProductRead(BaseModel):
    """Product at or below its reorder level."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sku: str
    quantity_on_hand: int
    reorder_level: int


class LowStockListRead(BaseModel):
    """Paginated low-stock product list."""

    items: list[LowStockProductRead]
    total: int
    page: int
    page_size: int
    pages: int
