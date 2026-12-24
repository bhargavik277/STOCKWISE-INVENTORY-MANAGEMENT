"""Dashboard analytics queries.

All numbers come from database aggregates or stored stock quantities. No
stock operation logic lives here, and every query uses joins or grouped
aggregates instead of loading full tables into Python.
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.product import Product
from app.models.stock_movement import MovementType, StockMovement
from app.models.supplier import Supplier
from app.models.user import User
from app.schemas.dashboard import (
    CategoryDistributionItemRead,
    CategoryDistributionRead,
    DashboardLowStockItemRead,
    DashboardOverviewRead,
    RecentActivityItemRead,
    RecentActivityListRead,
    RecentActivityUserRead,
    StockMovementAnalyticsRead,
    StockMovementDayRead,
)
from app.services.stock_service import INVALID_DATE_RANGE

DEFAULT_MOVEMENT_DAYS = 30
DEFAULT_RECENT_ACTIVITY_LIMIT = 10
MAX_RECENT_ACTIVITY_LIMIT = 100
UNCATEGORIZED_NAME = "Uncategorized"


def _money(value: Decimal | int | None) -> Decimal:
    """Return a Decimal rounded to two places for money fields."""
    if value is None:
        return Decimal("0.00")
    return Decimal(value).quantize(Decimal("0.01"))


def _movement_type_value(value: MovementType | str) -> str:
    if isinstance(value, MovementType):
        return value.value
    return str(value)


def _database_utc_today(db: Session) -> date:
    """Get today's date in UTC from the database clock."""
    today = db.scalar(select(cast(func.timezone("UTC", func.now()), Date)))
    if today is None:  # pragma: no cover - PostgreSQL now() always returns a value
        raise RuntimeError("Could not read the database date.")
    return today


def get_overview(db: Session) -> DashboardOverviewRead:
    """Return totals for products, categories, suppliers and stock value."""
    product_aggregates = (
        select(
            func.count(Product.id).label("total_products"),
            func.coalesce(func.sum(Product.quantity_on_hand), 0).label(
                "total_units_in_stock"
            ),
            func.coalesce(
                func.sum(Product.unit_price * Product.quantity_on_hand), 0
            ).label("total_inventory_value"),
            func.count(Product.id)
            .filter(Product.quantity_on_hand <= Product.reorder_level)
            .label("low_stock_products"),
            func.count(Product.id)
            .filter(Product.quantity_on_hand == 0)
            .label("out_of_stock_products"),
        ).subquery()
    )

    row = db.execute(
        select(
            product_aggregates.c.total_products,
            select(func.count(Category.id)).scalar_subquery().label(
                "total_categories"
            ),
            select(func.count(Supplier.id)).scalar_subquery().label(
                "total_suppliers"
            ),
            product_aggregates.c.total_units_in_stock,
            product_aggregates.c.total_inventory_value,
            product_aggregates.c.low_stock_products,
            product_aggregates.c.out_of_stock_products,
        )
    ).one()

    return DashboardOverviewRead(
        total_products=int(row.total_products or 0),
        total_categories=int(row.total_categories or 0),
        total_suppliers=int(row.total_suppliers or 0),
        total_units_in_stock=int(row.total_units_in_stock or 0),
        total_inventory_value=_money(row.total_inventory_value),
        low_stock_products=int(row.low_stock_products or 0),
        out_of_stock_products=int(row.out_of_stock_products or 0),
    )


def _resolve_movement_range(
    db: Session, start_date: date | None, end_date: date | None
) -> tuple[date, date]:
    """Apply default range rules and reject a backwards range."""
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=INVALID_DATE_RANGE,
        )

    if start_date is None and end_date is None:
        end_date = _database_utc_today(db)
        start_date = end_date - timedelta(days=DEFAULT_MOVEMENT_DAYS - 1)
    elif start_date is None:
        start_date = end_date - timedelta(days=DEFAULT_MOVEMENT_DAYS - 1)
    elif end_date is None:
        end_date = max(_database_utc_today(db), start_date)

    return start_date, end_date


def get_stock_movement_analytics(
    db: Session,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> StockMovementAnalyticsRead:
    """Return one row per UTC day with STOCK_IN and STOCK_OUT totals.

    Days without movements include zero values. Without a range, the response
    covers the last 30 UTC days, including today.
    """
    start, end = _resolve_movement_range(db, start_date, end_date)
    start_timestamp = datetime.combine(start, time.min, tzinfo=timezone.utc)
    end_timestamp = datetime.combine(
        end + timedelta(days=1), time.min, tzinfo=timezone.utc
    )
    day_expression = cast(func.timezone("UTC", StockMovement.created_at), Date)

    rows = db.execute(
        select(
            day_expression.label("day"),
            StockMovement.movement_type,
            func.coalesce(func.sum(StockMovement.quantity), 0).label("quantity"),
        )
        .where(
            StockMovement.created_at >= start_timestamp,
            StockMovement.created_at < end_timestamp,
        )
        .group_by(day_expression, StockMovement.movement_type)
    ).all()

    totals: dict[tuple[date, str], int] = {}
    for row in rows:
        totals[(row.day, _movement_type_value(row.movement_type))] = int(
            row.quantity or 0
        )

    items: list[StockMovementDayRead] = []
    current_day = start
    while current_day <= end:
        items.append(
            StockMovementDayRead(
                date=current_day,
                stock_in=totals.get((current_day, MovementType.STOCK_IN.value), 0),
                stock_out=totals.get(
                    (current_day, MovementType.STOCK_OUT.value), 0
                ),
            )
        )
        current_day += timedelta(days=1)

    return StockMovementAnalyticsRead(
        start_date=start, end_date=end, items=items
    )


def get_category_distribution(db: Session) -> CategoryDistributionRead:
    """Return stock totals by category plus an uncategorized group when used."""
    categorized_rows = db.execute(
        select(
            Category.id.label("category_id"),
            Category.name.label("category_name"),
            func.count(Product.id).label("product_count"),
            func.coalesce(func.sum(Product.quantity_on_hand), 0).label(
                "total_units"
            ),
            func.coalesce(
                func.sum(Product.unit_price * Product.quantity_on_hand), 0
            ).label("inventory_value"),
        )
        .select_from(Category)
        .outerjoin(Product, Product.category_id == Category.id)
        .group_by(Category.id, Category.name)
        .order_by(Category.name, Category.id)
    ).all()

    items = [
        CategoryDistributionItemRead(
            category_id=int(row.category_id),
            category_name=row.category_name,
            product_count=int(row.product_count or 0),
            total_units=int(row.total_units or 0),
            inventory_value=_money(row.inventory_value),
        )
        for row in categorized_rows
    ]

    uncategorized = db.execute(
        select(
            func.count(Product.id).label("product_count"),
            func.coalesce(func.sum(Product.quantity_on_hand), 0).label(
                "total_units"
            ),
            func.coalesce(
                func.sum(Product.unit_price * Product.quantity_on_hand), 0
            ).label("inventory_value"),
        )
        .select_from(Product)
        .where(Product.category_id.is_(None))
    ).one()

    if int(uncategorized.product_count or 0) > 0:
        items.append(
            CategoryDistributionItemRead(
                category_id=None,
                category_name=UNCATEGORIZED_NAME,
                product_count=int(uncategorized.product_count),
                total_units=int(uncategorized.total_units or 0),
                inventory_value=_money(uncategorized.inventory_value),
            )
        )

    return CategoryDistributionRead(items=items)


def list_low_stock(
    db: Session, *, page: int = 1, page_size: int = 20
) -> tuple[list[DashboardLowStockItemRead], int]:
    """Return low-stock products with category names, sorted by name."""
    condition = Product.quantity_on_hand <= Product.reorder_level
    total = (
        db.scalar(
            select(func.count()).select_from(Product).where(condition)
        )
        or 0
    )
    if total == 0 or (page - 1) * page_size >= total:
        return [], total

    rows = db.execute(
        select(Product, Category.name.label("category_name"))
        .outerjoin(Category, Category.id == Product.category_id)
        .where(condition)
        .order_by(Product.name, Product.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        DashboardLowStockItemRead(
            id=product.id,
            name=product.name,
            sku=product.sku,
            quantity_on_hand=product.quantity_on_hand,
            reorder_level=product.reorder_level,
            category_name=category_name,
        )
        for product, category_name in rows
    ]
    return items, total


def list_recent_activity(
    db: Session, *, limit: int = DEFAULT_RECENT_ACTIVITY_LIMIT
) -> RecentActivityListRead:
    """Return the latest stock movements, newest first, in one joined query."""
    rows = db.execute(
        select(
            StockMovement.id,
            Product.name.label("product_name"),
            Product.sku.label("sku"),
            StockMovement.movement_type,
            StockMovement.quantity,
            StockMovement.reference_number,
            User.id.label("user_id"),
            User.full_name.label("user_full_name"),
            StockMovement.created_at,
        )
        .join(Product, Product.id == StockMovement.product_id)
        .join(User, User.id == StockMovement.created_by)
        .order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
        .limit(limit)
    ).all()

    items = [
        RecentActivityItemRead(
            id=row.id,
            product_name=row.product_name,
            sku=row.sku,
            movement_type=row.movement_type,
            quantity=row.quantity,
            reference_number=row.reference_number,
            created_by_user=RecentActivityUserRead(
                id=row.user_id, full_name=row.user_full_name
            ),
            created_at=row.created_at,
        )
        for row in rows
    ]
    return RecentActivityListRead(items=items, limit=limit)
