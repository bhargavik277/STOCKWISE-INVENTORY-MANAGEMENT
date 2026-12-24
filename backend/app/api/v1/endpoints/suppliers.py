from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import AdminUser, CurrentUser
from app.db.session import get_db
from app.models.supplier import Supplier
from app.schemas.supplier import (
    SupplierCreate,
    SupplierListRead,
    SupplierRead,
    SupplierUpdate,
)
from app.services import supplier_service

router = APIRouter(prefix="/suppliers", tags=["suppliers"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=SupplierListRead)
def list_suppliers(
    _current_user: CurrentUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=150)] = None,
) -> SupplierListRead:
    """List suppliers with pagination and search by name."""
    items, total = supplier_service.list_suppliers(
        db, page=page, page_size=page_size, search=search
    )
    pages = (total + page_size - 1) // page_size if total else 0
    return SupplierListRead(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/{supplier_id}", response_model=SupplierRead)
def read_supplier(
    supplier_id: int, _current_user: CurrentUser, db: DbSession
) -> Supplier:
    """Return one supplier. Any signed-in user can read."""
    return supplier_service.get_supplier(db, supplier_id)


@router.post("", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
def create_supplier(payload: SupplierCreate, _admin: AdminUser, db: DbSession) -> Supplier:
    """Create a supplier. ADMIN only."""
    return supplier_service.create_supplier(db, payload)


@router.put("/{supplier_id}", response_model=SupplierRead)
def update_supplier(
    supplier_id: int, payload: SupplierUpdate, _admin: AdminUser, db: DbSession
) -> Supplier:
    """Replace a supplier's editable fields. ADMIN only."""
    return supplier_service.update_supplier(db, supplier_id, payload)


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supplier(supplier_id: int, _admin: AdminUser, db: DbSession) -> None:
    """Delete a supplier. Linked products stay with an empty supplier link. ADMIN only."""
    supplier_service.delete_supplier(db, supplier_id)
