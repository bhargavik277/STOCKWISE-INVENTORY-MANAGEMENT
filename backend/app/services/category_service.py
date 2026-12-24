"""Category CRUD business logic.

Route handlers stay thin and call these functions.
"""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.category import Category
from app.schemas.category import CategoryCreate, CategoryUpdate

CATEGORY_NOT_FOUND = "Category not found."
DUPLICATE_CATEGORY_NAME = "A category with this name already exists."


def list_categories(db: Session) -> list[Category]:
    """Return all categories sorted by name."""
    return list(db.scalars(select(Category).order_by(Category.name, Category.id)))


def get_category(db: Session, category_id: int) -> Category:
    """Return one category, or raise 404."""
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=CATEGORY_NOT_FOUND
        )
    return category


def _ensure_name_available(
    db: Session, name: str, exclude_id: int | None = None
) -> None:
    """Check names without regard to letter case, and raise 409 on a duplicate."""
    statement = select(Category.id).where(
        func.lower(func.btrim(Category.name)) == name.lower()
    )
    if exclude_id is not None:
        statement = statement.where(Category.id != exclude_id)
    if db.scalar(statement) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_CATEGORY_NAME
        )


def create_category(db: Session, data: CategoryCreate) -> Category:
    """Create a category. Return 409 if the name is already used."""
    _ensure_name_available(db, data.name)

    category = Category(name=data.name, description=data.description)
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        # The unique functional index catches same-name requests that pass the
        # check above at the same time.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_CATEGORY_NAME
        )
    db.refresh(category)
    return category


def update_category(db: Session, category_id: int, data: CategoryUpdate) -> Category:
    """Replace a category's name and description. Return 404 or 409 as needed."""
    category = get_category(db, category_id)
    _ensure_name_available(db, data.name, exclude_id=category.id)

    category.name = data.name
    category.description = data.description
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_CATEGORY_NAME
        )
    db.refresh(category)
    return category


def delete_category(db: Session, category_id: int) -> None:
    """Delete a category. Products stay and their category link becomes empty.

    products.category_id is ON DELETE SET NULL, so this never deletes products.
    """
    category = get_category(db, category_id)
    db.delete(category)
    db.commit()
