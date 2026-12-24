from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.client_ip import get_client_ip
from app.core.config import get_settings
from app.core.rate_limit import (
    LOGIN_EMAIL_LIMIT,
    LOGIN_EMAIL_WINDOW_SECONDS,
    LOGIN_IP_LIMIT,
    LOGIN_IP_WINDOW_SECONDS,
    LOGIN_RESERVATION_LEASE_SECONDS,
    REGISTER_IP_LIMIT,
    REGISTER_IP_WINDOW_SECONDS,
    check_or_raise,
    consume_or_raise,
    login_email_key,
    login_ip_key,
    register_ip_key,
    reserve_or_raise,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserRead, UserRegister
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

DbSession = Annotated[Session, Depends(get_db)]


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: DbSession, request: Request) -> User:
    """Create a STAFF account. Public requests cannot choose a role."""
    settings = get_settings()
    if settings.is_production or not settings.ALLOW_PUBLIC_REGISTRATION:
        # The service returns the canonical 403 before any DB work or hashing.
        return auth_service.register_user(db, payload)

    limiter = request.app.state.rate_limiter
    app_settings = request.app.state.settings
    client_ip = get_client_ip(request, app_settings.trusted_proxy_ips)
    consume_or_raise(
        limiter,
        register_ip_key(client_ip),
        REGISTER_IP_LIMIT,
        REGISTER_IP_WINDOW_SECONDS,
        "register_ip",
    )
    return auth_service.register_user(db, payload)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbSession, request: Request) -> TokenResponse:
    """Check email and password and return a signed JWT access token."""
    limiter = request.app.state.rate_limiter
    settings = request.app.state.settings
    client_ip = get_client_ip(request, settings.trusted_proxy_ips)
    ip_key = login_ip_key(client_ip)

    # Pre-check without consuming so requests already blocked by the IP limit
    # do not create email reservations or consume email quota.
    check_or_raise(
        limiter,
        ip_key,
        LOGIN_IP_LIMIT,
        LOGIN_IP_WINDOW_SECONDS,
        "login_ip",
    )

    email = auth_service.normalize_email(str(payload.email))
    email_key = login_email_key(email, settings.rate_limit_email_key_secret)

    # Atomic reservation before Argon2. Reservations count as in-flight
    # attempts, so concurrent requests cannot exceed the per-email limit.
    reservation = reserve_or_raise(
        limiter,
        email_key,
        LOGIN_EMAIL_LIMIT,
        LOGIN_EMAIL_WINDOW_SECONDS,
        LOGIN_RESERVATION_LEASE_SECONDS,
        "login_email",
    )

    settled = False
    try:
        # Pre-check the email reservation first. A request already blocked by
        # the email limit above does not consume the shared IP quota.
        consume_or_raise(
            limiter,
            ip_key,
            LOGIN_IP_LIMIT,
            LOGIN_IP_WINDOW_SECONDS,
            "login_ip",
        )

        try:
            user = auth_service.authenticate_user(db, email, payload.password)
        except HTTPException as exc:
            if exc.status_code == status.HTTP_401_UNAUTHORIZED:
                limiter.commit_failure(
                    email_key, reservation.token, LOGIN_EMAIL_WINDOW_SECONDS
                )
                settled = True
            raise

        # Successful login releases only this reservation and clears older
        # failures, while keeping failures committed by concurrent requests.
        limiter.release(email_key, reservation.token, reservation.started_at)
        settled = True
        return auth_service.issue_token(user)
    finally:
        if not settled:
            # Unexpected errors and rejected IP attempts release the slot
            # without keeping it as a password failure.
            limiter.release(email_key, reservation.token)


@router.get("/me", response_model=UserRead)
def read_me(current_user: CurrentUser) -> User:
    """Return the signed-in user from the Bearer token."""
    return current_user
