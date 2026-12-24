from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel

from app.models.stock_movement import MovementType


class DashboardOverviewRead(BaseModel):
    """Live inventory totals for the dashboard cards."""

    total_products: int
    total_categories: int
    total_suppliers: int
    total_units_in_stock: int
    total_inventory_value: Decimal
    low_stock_products: int
    out_of_stock_products: int


class StockMovementDayRead(BaseModel):
    """Stock-in and stock-out totals for one UTC day."""

    date: date
    stock_in: int
    stock_out: int


class StockMovementAnalyticsRead(BaseModel):
    """Daily movement totals for a line or bar chart."""

    start_date: date
    end_date: date
    items: list[StockMovementDayRead]


class CategoryDistributionItemRead(BaseModel):
    """Inventory totals for one category or the uncategorized group."""

    category_id: int | None
    category_name: str
    product_count: int
    total_units: int
    inventory_value: Decimal


class CategoryDistributionRead(BaseModel):
    """Category distribution rows for charts."""

    items: list[CategoryDistributionItemRead]


class DashboardLowStockItemRead(BaseModel):
    """Low-stock product with its category name when linked."""

    id: int
    name: str
    sku: str
    quantity_on_hand: int
    reorder_level: int
    category_name: str | None


class DashboardLowStockListRead(BaseModel):
    """Paginated low-stock summary."""

    items: list[DashboardLowStockItemRead]
    total: int
    page: int
    page_size: int
    pages: int


class RecentActivityUserRead(BaseModel):
    """Safe user summary for stock activity. No email or secret fields."""

    id: int
    full_name: str


class RecentActivityItemRead(BaseModel):
    """One recent stock movement with product and user details."""

    id: int
    product_name: str
    sku: str
    movement_type: MovementType
    quantity: int
    reference_number: str | None
    created_by_user: RecentActivityUserRead
    created_at: datetime


class RecentActivityListRead(BaseModel):
    """Latest stock movements, newest first."""

    items: list[RecentActivityItemRead]
    limit: int
