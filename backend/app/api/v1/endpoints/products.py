from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AdminUser, CurrentUser
from app.db.session import get_db
from app.models.product import Product
from app.schemas.product import (
    ProductCreate,
    ProductListRead,
    ProductRead,
    ProductUpdate,
)
from app.services import product_service

router = APIRouter(prefix="/products", tags=["products"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=ProductListRead)
def list_products(
    _current_user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=150)] = None,
    category_id: Annotated[int | None, Query(gt=0)] = None,
) -> ProductListRead:
    """List products with pagination, search by name or SKU, and category filter."""
    items, total = product_service.list_products(
        db,
        page=page,
        page_size=page_size,
        search=search,
        category_id=category_id,
    )
    pages = (total + page_size - 1) // page_size if total else 0
    return ProductListRead(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/{product_id}", response_model=ProductRead)
def read_product(
    product_id: int, _current_user: CurrentUser, db: DbSession
) -> Product:
    """Return one product. Any signed-in user can read."""
    return product_service.get_product(db, product_id)


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate, _admin: AdminUser, db: DbSession) -> Product:
    """Create a product with zero stock. ADMIN only."""
    return product_service.create_product(db, payload)


@router.put("/{product_id}", response_model=ProductRead)
def update_product(
    product_id: int, payload: ProductUpdate, _admin: AdminUser, db: DbSession
) -> Product:
    """Update editable product fields. Stock quantity is not changed. ADMIN only."""
    return product_service.update_product(db, product_id, payload)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: int, _admin: AdminUser, db: DbSession) -> None:
    """Delete a product without stock movements. ADMIN only."""
    product_service.delete_product(db, product_id)
