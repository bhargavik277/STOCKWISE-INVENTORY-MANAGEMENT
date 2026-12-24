from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.db.session import get_db
from app.schemas.dashboard import (
    CategoryDistributionRead,
    DashboardLowStockListRead,
    DashboardOverviewRead,
    RecentActivityListRead,
    StockMovementAnalyticsRead,
)
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/overview", response_model=DashboardOverviewRead)
def overview(
    _current_user: CurrentUser, db: DbSession
) -> DashboardOverviewRead:
    """Return live inventory totals. Any signed-in user can read."""
    return dashboard_service.get_overview(db)


@router.get("/stock-movements", response_model=StockMovementAnalyticsRead)
def stock_movements(
    _current_user: CurrentUser,
    db: DbSession,
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> StockMovementAnalyticsRead:
    """Daily STOCK_IN and STOCK_OUT totals in UTC. Any signed-in user can read."""
    return dashboard_service.get_stock_movement_analytics(
        db, start_date=start_date, end_date=end_date
    )


@router.get("/category-distribution", response_model=CategoryDistributionRead)
def category_distribution(
    _current_user: CurrentUser, db: DbSession
) -> CategoryDistributionRead:
    """Return stock totals by category and for uncategorized products."""
    return dashboard_service.get_category_distribution(db)


@router.get("/low-stock", response_model=DashboardLowStockListRead)
def low_stock(
    _current_user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DashboardLowStockListRead:
    """List low-stock products with category names. Any signed-in user can read."""
    items, total = dashboard_service.list_low_stock(
        db, page=page, page_size=page_size
    )
    pages = (total + page_size - 1) // page_size if total else 0
    return DashboardLowStockListRead(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/recent-activity", response_model=RecentActivityListRead)
def recent_activity(
    _current_user: CurrentUser,
    db: DbSession,
    limit: Annotated[
        int,
        Query(
            ge=1,
            le=dashboard_service.MAX_RECENT_ACTIVITY_LIMIT,
        ),
    ] = dashboard_service.DEFAULT_RECENT_ACTIVITY_LIMIT,
) -> RecentActivityListRead:
    """Return the latest stock movements. Any signed-in user can read."""
    return dashboard_service.list_recent_activity(db, limit=limit)
