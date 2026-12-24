"""User registration and login logic.

Route handlers stay thin and call these functions.
"""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    hash_password,
    spend_dummy_verify,
    verify_password,
)
from app.models.user import User, UserRole
from app.schemas.auth import TokenResponse
from app.schemas.user import UserRegister

INVALID_CREDENTIALS_DETAIL = "Incorrect email or password."
REGISTRATION_DISABLED_DETAIL = "Public registration is disabled."


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_user_by_email(db: Session, email: str) -> User | None:
    """Find a user by email. The comparison ignores letter case."""
    return db.scalar(select(User).where(func.lower(User.email) == normalize_email(email)))


def _invalid_credentials() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=INVALID_CREDENTIALS_DETAIL,
        headers={"WWW-Authenticate": "Bearer"},
    )


def register_user(db: Session, data: UserRegister) -> User:
    """Create a new user. Public registration always gives the STAFF role."""
    settings = get_settings()
    # Production never allows public registration, even if the flag is set.
    if settings.is_production or not settings.ALLOW_PUBLIC_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=REGISTRATION_DISABLED_DETAIL,
        )

    email = normalize_email(str(data.email))

    if get_user_by_email(db, email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=data.full_name,
        email=email,
        hashed_password=hash_password(data.password),
        role=UserRole.STAFF,  # Fixed: the public endpoint never sets the role.
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Two requests with the same email can pass the check above at the same
        # time. The unique constraint on users.email stops the second one.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    """Check the email and password. Return the active user, or raise 401.

    Every failure (unknown email, wrong password, inactive account) uses the
    same message, so the response does not reveal which part was wrong.
    """
    user = get_user_by_email(db, email)

    if user is None:
        spend_dummy_verify(password)
        raise _invalid_credentials()

    if not verify_password(password, user.hashed_password):
        raise _invalid_credentials()

    if not user.is_active:
        raise _invalid_credentials()

    return user


def issue_token(user: User) -> TokenResponse:
    """Create a signed JWT access token for the user."""
    settings = get_settings()
    token = create_access_token(subject=user.id, role=user.role.value)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
