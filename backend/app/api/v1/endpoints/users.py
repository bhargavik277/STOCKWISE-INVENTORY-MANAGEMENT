from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import AdminUser
from app.core.client_ip import get_client_ip
from app.core.rate_limit import (
    ADMIN_CREATE_IP_LIMIT,
    ADMIN_CREATE_IP_WINDOW_SECONDS,
    ADMIN_CREATE_USER_LIMIT,
    ADMIN_CREATE_USER_WINDOW_SECONDS,
    admin_create_admin_key,
    admin_create_ip_key,
    check_or_raise,
    consume_or_raise,
)
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.user import (
    UserCreate,
    UserListRead,
    UserRead,
    UserRoleUpdate,
    UserStatusUpdate,
    UserUpdate,
)
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=UserListRead)
def list_users(
    _admin: AdminUser,
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=150)] = None,
    role: Annotated[UserRole | None, Query()] = None,
    is_active: Annotated[bool | None, Query()] = None,
) -> UserListRead:
    """List users with pagination, search and role/active filters. ADMIN only."""
    items, total = user_service.list_users(
        db,
        page=page,
        page_size=page_size,
        search=search,
        role=role,
        is_active=is_active,
    )
    pages = (total + page_size - 1) // page_size if total else 0
    return UserListRead(
        items=items, total=total, page=page, page_size=page_size, pages=pages
    )


@router.get("/{user_id}", response_model=UserRead)
def read_user(user_id: int, _admin: AdminUser, db: DbSession) -> User:
    """Return one user. ADMIN only."""
    return user_service.get_user(db, user_id)


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    admin: AdminUser,
    db: DbSession,
    request: Request,
) -> User:
    """Create a STAFF account. ADMIN only."""
    limiter = request.app.state.rate_limiter
    settings = request.app.state.settings
    client_ip = get_client_ip(request, settings.trusted_proxy_ips)
    ip_key = admin_create_ip_key(client_ip)
    admin_key = admin_create_admin_key(admin.id)

    # Check both limits before consuming either, so an already-blocked ADMIN
    # or IP does not unfairly consume the other shared quota.
    check_or_raise(
        limiter,
        admin_key,
        ADMIN_CREATE_USER_LIMIT,
        ADMIN_CREATE_USER_WINDOW_SECONDS,
        "admin_create_admin",
    )
    check_or_raise(
        limiter,
        ip_key,
        ADMIN_CREATE_IP_LIMIT,
        ADMIN_CREATE_IP_WINDOW_SECONDS,
        "admin_create_ip",
    )
    consume_or_raise(
        limiter,
        admin_key,
        ADMIN_CREATE_USER_LIMIT,
        ADMIN_CREATE_USER_WINDOW_SECONDS,
        "admin_create_admin",
    )
    consume_or_raise(
        limiter,
        ip_key,
        ADMIN_CREATE_IP_LIMIT,
        ADMIN_CREATE_IP_WINDOW_SECONDS,
        "admin_create_ip",
    )
    return user_service.create_user(db, payload)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: int, payload: UserUpdate, _admin: AdminUser, db: DbSession
) -> User:
    """Update permitted user fields (full_name, email). ADMIN only."""
    return user_service.update_user(db, user_id, payload)


@router.patch("/{user_id}/status", response_model=UserRead)
def update_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    admin: AdminUser,
    db: DbSession,
) -> User:
    """Activate or deactivate an account. ADMIN only."""
    return user_service.update_user_status(
        db, user_id, payload, current_admin=admin
    )


@router.patch("/{user_id}/role", response_model=UserRead)
def update_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    admin: AdminUser,
    db: DbSession,
) -> User:
    """Change a user role between STAFF and ADMIN. ADMIN only."""
    return user_service.update_user_role(db, user_id, payload, current_admin=admin)
