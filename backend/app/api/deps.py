"""Reusable FastAPI dependencies for authentication and authorization."""

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import TOKEN_TYPE, decode_access_token
from app.db.session import get_db
from app.models.user import User, UserRole

# auto_error=False: we raise our own 401 error, so a missing header and a bad
# token give the same clear response.
bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Return the active user from the Bearer token, or raise 401.

    The token is rejected if it is missing, malformed, has a bad signature, is
    expired, or belongs to a user that no longer exists or is inactive.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.InvalidTokenError:
        raise _unauthorized()

    if payload.get("type") != TOKEN_TYPE:
        raise _unauthorized()

    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        raise _unauthorized()

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized()

    # The role claim must match the stored role, so a changed role takes effect at once.
    if payload.get("role") != user.role.value:
        raise _unauthorized()

    return user


# Type alias for routes that need any signed-in user:
#   def route(current_user: CurrentUser): ...
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(current_user: CurrentUser) -> User:
    """Allow only users with the ADMIN role. Raise 403 for other signed-in users."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access is required.",
        )
    return current_user


# Type alias for ADMIN-only routes:
#   def route(admin: AdminUser): ...
AdminUser = Annotated[User, Depends(require_admin)]
