from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import AdminUser, CurrentUser
from app.db.session import get_db
from app.models.category import Category
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.services import category_service

router = APIRouter(prefix="/categories", tags=["categories"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[CategoryRead])
def list_categories(_current_user: CurrentUser, db: DbSession) -> list[Category]:
    """List all categories. Any signed-in user can read."""
    return category_service.list_categories(db)


@router.get("/{category_id}", response_model=CategoryRead)
def read_category(
    category_id: int, _current_user: CurrentUser, db: DbSession
) -> Category:
    """Return one category. Any signed-in user can read."""
    return category_service.get_category(db, category_id)


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate, _admin: AdminUser, db: DbSession) -> Category:
    """Create a category. ADMIN only."""
    return category_service.create_category(db, payload)


@router.put("/{category_id}", response_model=CategoryRead)
def update_category(
    category_id: int, payload: CategoryUpdate, _admin: AdminUser, db: DbSession
) -> Category:
    """Replace a category. ADMIN only."""
    return category_service.update_category(db, category_id, payload)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, _admin: AdminUser, db: DbSession) -> None:
    """Delete a category. Products stay and lose their category link. ADMIN only."""
    category_service.delete_category(db, category_id)
