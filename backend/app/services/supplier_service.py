"""Supplier CRUD business logic.

Route handlers stay thin and call these functions.
"""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.supplier import Supplier
from app.schemas.supplier import SupplierCreate, SupplierUpdate

SUPPLIER_NOT_FOUND = "Supplier not found."
DUPLICATE_SUPPLIER_NAME = "A supplier with this name already exists."


def _escape_like(value: str) -> str:
    """Escape LIKE wildcard characters so search matches them literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_suppliers(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
) -> tuple[list[Supplier], int]:
    """Return one page of suppliers and the total count.

    Search matches supplier name without letter-case sensitivity.
    """
    filters = []
    if search is not None and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        filters.append(Supplier.name.ilike(pattern, escape="\\"))

    count_statement = select(func.count()).select_from(Supplier)
    items_statement = select(Supplier)
    if filters:
        count_statement = count_statement.where(*filters)
        items_statement = items_statement.where(*filters)

    total = db.scalar(count_statement) or 0
    if total == 0 or (page - 1) * page_size >= total:
        return [], total
    items = list(
        db.scalars(
            items_statement.order_by(Supplier.name, Supplier.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def get_supplier(db: Session, supplier_id: int) -> Supplier:
    """Return one supplier, or raise 404."""
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=SUPPLIER_NOT_FOUND
        )
    return supplier


def _ensure_name_available(
    db: Session, name: str, exclude_id: int | None = None
) -> None:
    """Check names without regard to letter case, and raise 409 on a duplicate."""
    statement = select(Supplier.id).where(
        func.lower(func.btrim(Supplier.name)) == name.lower()
    )
    if exclude_id is not None:
        statement = statement.where(Supplier.id != exclude_id)
    if db.scalar(statement) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_SUPPLIER_NAME
        )


def create_supplier(db: Session, data: SupplierCreate) -> Supplier:
    """Create a supplier. Return 409 if the name is already used."""
    _ensure_name_available(db, data.name)

    supplier = Supplier(
        name=data.name,
        contact_person=data.contact_person,
        email=data.email,
        phone=data.phone,
        address=data.address,
    )
    db.add(supplier)
    try:
        db.commit()
    except IntegrityError:
        # The unique functional index catches same-name requests that pass the
        # check above at the same time.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_SUPPLIER_NAME
        )
    db.refresh(supplier)
    return supplier


def update_supplier(
    db: Session, supplier_id: int, data: SupplierUpdate
) -> Supplier:
    """Replace a supplier's editable fields. Return 404 or 409 as needed."""
    supplier = get_supplier(db, supplier_id)
    _ensure_name_available(db, data.name, exclude_id=supplier.id)

    supplier.name = data.name
    supplier.contact_person = data.contact_person
    supplier.email = data.email
    supplier.phone = data.phone
    supplier.address = data.address
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_SUPPLIER_NAME
        )
    db.refresh(supplier)
    return supplier


def delete_supplier(db: Session, supplier_id: int) -> None:
    """Delete a supplier. Products stay and their supplier link becomes empty.

    products.supplier_id is ON DELETE SET NULL, so this never deletes products
    or stock movement history.
    """
    supplier = get_supplier(db, supplier_id)
    db.delete(supplier)
    db.commit()
