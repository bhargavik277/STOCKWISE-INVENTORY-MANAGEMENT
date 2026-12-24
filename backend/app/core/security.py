"""Password hashing (Argon2) and JWT access-token helpers."""

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings

# Argon2id with the library's recommended default parameters.
_password_hasher = PasswordHasher()

# A fixed hash checked when the email is unknown. It makes login take about
# the same time for a real and a missing account, which reduces user enumeration.
_DUMMY_HASH = _password_hasher.hash("stockwise-dummy-password")

TOKEN_TYPE = "access"


def hash_password(password: str) -> str:
    """Return an Argon2 hash of the password."""
    return _password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Return True if the password matches the stored Argon2 hash."""
    try:
        return _password_hasher.verify(hashed_password, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def spend_dummy_verify(password: str) -> None:
    """Run one Argon2 check for an unknown account, then throw the result away."""
    try:
        _password_hasher.verify(_DUMMY_HASH, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        pass


def create_access_token(
    subject: str | int,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token with the user ID and role as claims."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    lifetime = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    payload = {
        "sub": str(subject),
        "role": role,
        "type": TOKEN_TYPE,
        "iat": now,
        "exp": now + lifetime,
    }
    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """Validate the signature and expiry, and return the token claims.

    Raises jwt.InvalidTokenError (or a subclass such as ExpiredSignatureError)
    when the token is not valid.
    """
    settings = get_settings()
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["exp", "sub"]},
    )
