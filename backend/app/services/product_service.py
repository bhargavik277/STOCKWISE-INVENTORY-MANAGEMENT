"""Product CRUD business logic.

Route handlers stay thin and call these functions. Stock quantity is never
changed here; stock operations in Stage 5 own quantity_on_hand.
"""

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.models.supplier import Supplier
from app.schemas.product import ProductCreate, ProductUpdate

PRODUCT_NOT_FOUND = "Product not found."
DUPLICATE_SKU = "A product with this SKU already exists."
CATEGORY_DOES_NOT_EXIST = "Category does not exist."
SUPPLIER_DOES_NOT_EXIST = "Supplier does not exist."
PRODUCT_HAS_MOVEMENTS = "Product has stock movements and cannot be deleted."
SKU_UNIQUE_CONSTRAINTS = frozenset({"uq_products_sku_normalized", "uq_products_sku"})


def _is_duplicate_sku_error(exc: IntegrityError) -> bool:
    """Return True only when IntegrityError was raised by the SKU unique index."""
    diag = getattr(exc.orig, "diag", None)
    constraint_name = getattr(diag, "constraint_name", None)
    if constraint_name is not None:
        return constraint_name in SKU_UNIQUE_CONSTRAINTS
    return any(name in str(exc.orig) for name in SKU_UNIQUE_CONSTRAINTS)


def get_product(db: Session, product_id: int) -> Product:
    """Return one product, or raise 404."""
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=PRODUCT_NOT_FOUND
        )
    return product


def _escape_like(value: str) -> str:
    """Escape LIKE wildcard characters so search matches them literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_products(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    category_id: int | None = None,
) -> tuple[list[Product], int]:
    """Return one page of products and the total count.

    Search matches product name or SKU without letter-case sensitivity.
    category_id filters by exact category.
    """
    filters = []
    if category_id is not None:
        filters.append(Product.category_id == category_id)
    if search is not None and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        filters.append(
            or_(
                Product.name.ilike(pattern, escape="\\"),
                Product.sku.ilike(pattern, escape="\\"),
            )
        )

    count_statement = select(func.count()).select_from(Product)
    items_statement = select(Product)
    if filters:
        count_statement = count_statement.where(*filters)
        items_statement = items_statement.where(*filters)

    total = db.scalar(count_statement) or 0
    if total == 0 or (page - 1) * page_size >= total:
        return [], total
    items = list(
        db.scalars(
            items_statement.order_by(Product.name, Product.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def _validate_references(
    db: Session, category_id: int | None, supplier_id: int | None
) -> None:
    """Make sure provided category and supplier IDs point to real rows."""
    if category_id is not None and db.get(Category, category_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=CATEGORY_DOES_NOT_EXIST,
        )
    if supplier_id is not None and db.get(Supplier, supplier_id) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=SUPPLIER_DOES_NOT_EXIST,
        )


def _ensure_sku_available(
    db: Session, sku: str, exclude_id: int | None = None
) -> None:
    """Check SKUs without regard to letter case or outer whitespace, raising 409."""
    statement = select(Product.id).where(
        func.lower(func.btrim(Product.sku)) == sku.strip().lower()
    )
    if exclude_id is not None:
        statement = statement.where(Product.id != exclude_id)
    if db.scalar(statement) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_SKU
        )


def create_product(db: Session, data: ProductCreate) -> Product:
    """Create a product. New products always start with zero quantity."""
    _validate_references(db, data.category_id, data.supplier_id)
    _ensure_sku_available(db, data.sku)

    product = Product(
        name=data.name,
        sku=data.sku,
        description=data.description,
        category_id=data.category_id,
        supplier_id=data.supplier_id,
        unit_price=data.unit_price,
        reorder_level=data.reorder_level,
        quantity_on_hand=0,  # Fixed: stock comes only from stock operations.
    )
    db.add(product)
    try:
        db.commit()
    except IntegrityError as exc:
        # The normalized unique index catches same-SKU requests that pass the
        # check above at the same time; unrelated constraints must not be masked.
        db.rollback()
        if _is_duplicate_sku_error(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_SKU
            )
        raise
    db.refresh(product)
    return product


def update_product(
    db: Session, product_id: int, data: ProductUpdate
) -> Product:
    """Replace a product's editable fields. quantity_on_hand stays unchanged."""
    product = get_product(db, product_id)
    _validate_references(db, data.category_id, data.supplier_id)
    _ensure_sku_available(db, data.sku, exclude_id=product.id)

    product.name = data.name
    product.sku = data.sku
    product.description = data.description
    product.category_id = data.category_id
    product.supplier_id = data.supplier_id
    product.unit_price = data.unit_price
    product.reorder_level = data.reorder_level
    # quantity_on_hand is not assigned here on purpose.
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_duplicate_sku_error(exc):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_SKU
            )
        raise
    db.refresh(product)
    return product


def delete_product(db: Session, product_id: int) -> None:
    """Delete a product that has no stock movements.

    Stock movements point to products with ON DELETE RESTRICT. A product with
    movement history raises 409 and is kept, so the audit history stays intact.
    """
    product = get_product(db, product_id)

    movement_id = db.scalar(
        select(StockMovement.id)
        .where(StockMovement.product_id == product.id)
        .limit(1)
    )
    if movement_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=PRODUCT_HAS_MOVEMENTS
        )

    db.delete(product)
    try:
        db.commit()
    except IntegrityError:
        # Safety net: a movement added at the same moment blocks the delete.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=PRODUCT_HAS_MOVEMENTS
        )
