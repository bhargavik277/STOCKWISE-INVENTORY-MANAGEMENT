"""User management business logic.

Route handlers stay thin and call these functions.
"""

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserRoleUpdate, UserStatusUpdate, UserUpdate

USER_NOT_FOUND = "User not found."
DUPLICATE_EMAIL = "An account with this email already exists."
CANNOT_DEACTIVATE_SELF = "You cannot deactivate your own account."
CANNOT_DEMOTE_SELF = "You cannot change your own role."
LAST_ACTIVE_ADMIN = "At least one active administrator is required."


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _escape_like(value: str) -> str:
    """Escape LIKE wildcard characters so search matches them literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_users(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
) -> tuple[list[User], int]:
    """Return one page of users and the total count.

    Search matches full name or email without letter-case sensitivity.
    role and is_active filter by exact values.
    """
    filters = []
    if search is not None and search.strip():
        pattern = f"%{_escape_like(search.strip())}%"
        filters.append(
            or_(
                User.full_name.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
            )
        )
    if role is not None:
        filters.append(User.role == role)
    if is_active is not None:
        filters.append(User.is_active.is_(is_active))

    count_statement = select(func.count()).select_from(User)
    items_statement = select(User)
    if filters:
        count_statement = count_statement.where(*filters)
        items_statement = items_statement.where(*filters)

    total = db.scalar(count_statement) or 0
    if total == 0 or (page - 1) * page_size >= total:
        return [], total
    items = list(
        db.scalars(
            items_statement.order_by(User.full_name, User.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return items, total


def get_user(db: Session, user_id: int) -> User:
    """Return one user, or raise 404."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=USER_NOT_FOUND
        )
    return user


def _ensure_email_available(
    db: Session, email: str, exclude_id: int | None = None
) -> None:
    """Check emails without regard to letter case, and raise 409 on a duplicate."""
    statement = select(User.id).where(func.lower(User.email) == email.lower())
    if exclude_id is not None:
        statement = statement.where(User.id != exclude_id)
    if db.scalar(statement) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_EMAIL
        )


def create_user(db: Session, data: UserCreate) -> User:
    """Create a STAFF account. Return 409 if the email is already used."""
    email = _normalize_email(str(data.email))
    _ensure_email_available(db, email)

    user = User(
        full_name=data.full_name,
        email=email,
        hashed_password=hash_password(data.password),
        role=UserRole.STAFF,  # Admin-created accounts start as STAFF.
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # The unique constraint on users.email catches same-email requests
        # that pass the check above at the same time.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_EMAIL
        )
    db.refresh(user)
    return user


def update_user(db: Session, user_id: int, data: UserUpdate) -> User:
    """Update a user's permitted fields. Raise 404 or 409 as needed."""
    user = get_user(db, user_id)

    if "full_name" in data.model_fields_set:
        user.full_name = data.full_name
    if "email" in data.model_fields_set:
        email = _normalize_email(str(data.email))
        _ensure_email_available(db, email, exclude_id=user.id)
        user.email = email

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_EMAIL
        )
    db.refresh(user)
    return user


def _lock_active_admins(db: Session) -> list[User]:
    """Lock active ADMIN rows so concurrent removals cannot leave none active."""
    return list(
        db.scalars(
            select(User)
            .where(User.role == UserRole.ADMIN, User.is_active.is_(True))
            .with_for_update()
        )
    )


def update_user_status(
    db: Session,
    user_id: int,
    data: UserStatusUpdate,
    *,
    current_admin: User,
) -> User:
    """Activate or deactivate an account, with self and last-admin safeguards."""
    user = get_user(db, user_id)

    if not data.is_active:
        if user.id == current_admin.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=CANNOT_DEACTIVATE_SELF,
            )
        if user.role == UserRole.ADMIN and user.is_active:
            if len(_lock_active_admins(db)) <= 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=LAST_ACTIVE_ADMIN,
                )

    user.is_active = data.is_active
    db.commit()
    db.refresh(user)
    return user


def update_user_role(
    db: Session,
    user_id: int,
    data: UserRoleUpdate,
    *,
    current_admin: User,
) -> User:
    """Change a user role, with self-demotion and last-admin safeguards."""
    user = get_user(db, user_id)
    new_role = data.role

    if new_role == user.role:
        return user

    if user.id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=CANNOT_DEMOTE_SELF,
        )

    if user.role == UserRole.ADMIN and user.is_active and new_role != UserRole.ADMIN:
        if len(_lock_active_admins(db)) <= 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=LAST_ACTIVE_ADMIN,
            )

    user.role = new_role
    db.commit()
    db.refresh(user)
    return user
