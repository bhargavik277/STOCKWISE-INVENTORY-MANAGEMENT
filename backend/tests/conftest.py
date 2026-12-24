"""Shared test fixtures.

Tests run only against the isolated local PostgreSQL database
``stockwise_test_db``. The test URL comes from TEST_DATABASE_URL (process
environment or backend/.env.test) and must pass the fail-closed safety guard
before any application module reads settings.

Each test runs inside an outer transaction that is rolled back at the end.
No test data is kept in the database.
"""

import os
from collections.abc import Generator

from app.core.test_database import (
    assert_connected_to_test_database,
    load_test_database_url,
)

# Load and validate TEST_DATABASE_URL before importing app modules that read
# settings. Setting DATABASE_URL here overrides backend/.env for this test
# process only; backend/.env itself is never changed.
os.environ["DATABASE_URL"] = load_test_database_url()
os.environ["ENVIRONMENT"] = "test"
# Public registration is explicitly enabled for the test environment.
os.environ["ALLOW_PUBLIC_REGISTRATION"] = "true"
# Synthetic test-only HMAC secret for hashed rate-limit email keys.
os.environ["RATE_LIMIT_EMAIL_KEY_SECRET"] = (
    "test-hmac-secret-9f4b2c7e1a8d5f3c6b9e2d7a4c1f8e5b"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db.session import engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402

TEST_PASSWORD = "Stockwise123"


@pytest.fixture(autouse=True)
def _reset_settings_cache() -> Generator[None, None, None]:
    """Keep cached settings isolated when a test changes environment values."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> Generator[None, None, None]:
    """Clear in-memory limiter state so tests stay isolated."""
    limiter = getattr(app.state, "rate_limiter", None)
    if limiter is not None:
        limiter.reset_all()
    yield
    if limiter is not None:
        limiter.reset_all()


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    connection = engine.connect()
    # Begin first: the runtime guard runs read-only SELECTs, which would
    # otherwise open an implicit transaction and block begin().
    transaction = connection.begin()
    session = None
    try:
        # Runtime guard: fail closed if the open connection is not stockwise_test_db.
        assert_connected_to_test_database(connection)
        # join_transaction_mode="create_savepoint": code that calls commit() commits
        # only a savepoint. The outer transaction still rolls back after the test.
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        yield session
    finally:
        if session is not None:
            session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def _create_user(db_session: Session, email: str, role: UserRole) -> User:
    user = User(
        full_name=f"Test {role.value.title()}",
        email=email,
        hashed_password=hash_password(TEST_PASSWORD),
        role=role,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(subject=user.id, role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_user(db_session: Session) -> User:
    return _create_user(db_session, "admin@example.com", UserRole.ADMIN)


@pytest.fixture()
def staff_user(db_session: Session) -> User:
    return _create_user(db_session, "staff@example.com", UserRole.STAFF)


@pytest.fixture()
def admin_headers(admin_user: User) -> dict[str, str]:
    return _auth_headers(admin_user)


@pytest.fixture()
def staff_headers(staff_user: User) -> dict[str, str]:
    return _auth_headers(staff_user)
