from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AdminUser, CurrentUser
from app.db.session import get_db
from app.models.stock_movement import MovementType, StockMovement
from app.schemas.stock import (
    LowStockListRead,
    StockInRequest,
    StockMovementListRead,
    StockMovementRead,
    StockOutRequest,
)
from app.services import stock_service

router = APIRouter(prefix="/stock", tags=["stock"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/in", response_model=StockMovementRead, status_code=status.HTTP_201_CREATED)
def stock_in(
    payload: StockInRequest, admin: AdminUser, db: DbSession
) -> StockMovement:
    """Add stock to a product and record a STOCK_IN movement. ADMIN only."""
    return stock_service.stock_in(db, payload, user_id=admin.id)


@router.post(
    "/out", response_model=StockMovementRead, status_code=status.HTTP_201_CREATED
)
def stock_out(
    payload: StockOutRequest, admin: AdminUser, db: DbSession
) -> StockMovement:
    """Remove stock from a product and record a STOCK_OUT movement. ADMIN only."""
    return stock_service.stock_out(db, payload, user_id=admin.id)


@router.get("/movements", response_model=StockMovementListRead)
def list_movements(
    _current_user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    product_id: Annotated[int | None, Query(gt=0)] = None,
    movement_type: Annotated[MovementType | None, Query()] = None,
    start_date: Annotated[datetime | None, Query()] = None,
    end_date: Annotated[datetime | None, Query()] = None,
) -> StockMovementListRead:
    """List stock movements, newest first. Filter by product, type and date range."""
    items, total = stock_service.list_movements(
        db,
        page=page,
        page_size=page_size,
        product_id=product_id,
        movement_type=movement_type,
        start_date=start_date,
        end_date=end_date,
    )
    pages = (total + page_size - 1) // page_size if total else 0
    return StockMovementListRead(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/movements/{movement_id}", response_model=StockMovementRead)
def read_movement(
    movement_id: int, _current_user: CurrentUser, db: DbSession
) -> StockMovement:
    """Return one stock movement. Any signed-in user can read."""
    return stock_service.get_movement(db, movement_id)


@router.get("/low-stock", response_model=LowStockListRead)
def low_stock(
    _current_user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> LowStockListRead:
    """List products at or below their reorder level. Any signed-in user can read."""
    items, total = stock_service.list_low_stock(
        db, page=page, page_size=page_size
    )
    pages = (total + page_size - 1) // page_size if total else 0
    return LowStockListRead(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )
