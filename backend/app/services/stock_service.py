"""Stock operations and stock history business logic.

Stock-in and stock-out change products.quantity_on_hand and add one
StockMovement row in the same database transaction. A row-level lock on the
product makes concurrent stock-out requests wait for each other, so stock
cannot become negative.
"""

from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.models.product import Product
from app.models.stock_movement import MovementType, StockMovement
from app.schemas.stock import StockChangeRequest

PRODUCT_NOT_FOUND = "Product not found."
MOVEMENT_NOT_FOUND = "Stock movement not found."
INSUFFICIENT_STOCK = "Insufficient stock for this product."
STOCK_OPERATION_FAILED = "Stock operation failed."
INVALID_DATE_RANGE = "start_date must not be after end_date."


def _apply_stock_change(
    db: Session,
    data: StockChangeRequest,
    *,
    movement_type: MovementType,
    user_id: int,
) -> StockMovement:
    """Change one product's stock and add its movement in one transaction."""
    product = db.scalar(
        select(Product).where(Product.id == data.product_id).with_for_update()
    )
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=PRODUCT_NOT_FOUND
        )

    if movement_type is MovementType.STOCK_OUT:
        if data.quantity > product.quantity_on_hand:
            # Release the row lock now; nothing was changed.
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=INSUFFICIENT_STOCK
            )
        product.quantity_on_hand -= data.quantity
    else:
        product.quantity_on_hand += data.quantity

    movement = StockMovement(
        product_id=product.id,
        movement_type=movement_type,
        quantity=data.quantity,
        reference_number=data.reference_number,
        note=data.notes,
        created_by=user_id,
    )
    db.add(movement)

    try:
        # One commit saves the quantity update and the movement together.
        # If either insert or update fails, both are rolled back.
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=STOCK_OPERATION_FAILED,
        )

    db.refresh(movement)
    return movement


def stock_in(
    db: Session, data: StockChangeRequest, *, user_id: int
) -> StockMovement:
    """Add stock to a product. ADMIN route."""
    return _apply_stock_change(
        db, data, movement_type=MovementType.STOCK_IN, user_id=user_id
    )


def stock_out(
    db: Session, data: StockChangeRequest, *, user_id: int
) -> StockMovement:
    """Remove stock from a product. ADMIN route."""
    return _apply_stock_change(
        db, data, movement_type=MovementType.STOCK_OUT, user_id=user_id
    )


def list_movements(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    product_id: int | None = None,
    movement_type: MovementType | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> tuple[list[StockMovement], int]:
    """Return one page of stock movements, newest first."""
    if start_date is not None and end_date is not None:
        try:
            invalid_range = start_date > end_date
        except TypeError:
            invalid_range = True  # One value has a timezone and the other does not.
        if invalid_range:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=INVALID_DATE_RANGE,
            )

    filters = []
    if product_id is not None:
        filters.append(StockMovement.product_id == product_id)
    if movement_type is not None:
        filters.append(StockMovement.movement_type == movement_type)
    if start_date is not None:
        filters.append(StockMovement.created_at >= start_date)
    if end_date is not None:
        filters.append(StockMovement.created_at <= end_date)

    count_statement = select(func.count()).select_from(StockMovement)
    items_statement = select(StockMovement).options(
        joinedload(StockMovement.product),
        joinedload(StockMovement.created_by_user),
    )
    if filters:
        count_statement = count_statement.where(*filters)
        items_statement = items_statement.where(*filters)

    total = db.scalar(count_statement) or 0
    if total == 0 or (page - 1) * page_size >= total:
        return [], total
    items = list(
        db.scalars(
            items_statement.order_by(
                StockMovement.created_at.desc(), StockMovement.id.desc()
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def get_movement(db: Session, movement_id: int) -> StockMovement:
    """Return one stock movement, or raise 404."""
    movement = db.scalar(
        select(StockMovement)
        .options(
            joinedload(StockMovement.product),
            joinedload(StockMovement.created_by_user),
        )
        .where(StockMovement.id == movement_id)
    )
    if movement is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=MOVEMENT_NOT_FOUND
        )
    return movement


def list_low_stock(
    db: Session, *, page: int = 1, page_size: int = 20
) -> tuple[list[Product], int]:
    """Return products where quantity_on_hand <= reorder_level, sorted by name."""
    condition = Product.quantity_on_hand <= Product.reorder_level

    total = (
        db.scalar(
            select(func.count()).select_from(Product).where(condition)
        )
        or 0
    )
    if total == 0 or (page - 1) * page_size >= total:
        return [], total
    items = list(
        db.scalars(
            select(Product)
            .where(condition)
            .order_by(Product.name, Product.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total
