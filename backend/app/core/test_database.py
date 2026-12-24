"""Safety helpers for the isolated backend test database.

Tests and test migrations must use a dedicated TEST_DATABASE_URL. These helpers
fail closed (raise before any connection is opened, or before any test or
migration writes) when the URL is missing, malformed, or does not point at the
expected local PostgreSQL test database.

Error messages never include the URL, user name or password.
"""

from __future__ import annotations

import ipaddress
import os
from pathlib import Path

from sqlalchemy.engine import Connection, make_url

# backend/.env.test, resolved from this file so it works from any directory.
TEST_ENV_FILE = Path(__file__).resolve().parents[2] / ".env.test"

EXPECTED_DATABASE_NAME = "stockwise_test_db"
EXPECTED_USER = "stockwise"
EXPECTED_DRIVER = "postgresql+psycopg"
EXPECTED_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
EXPECTED_PORT = 5432


class UnsafeTestDatabaseError(RuntimeError):
    """Raised when the test database configuration is missing or unsafe."""


def _read_env_file_value(path: Path, key: str) -> str | None:
    """Read one key from a simple KEY=VALUE env file without loading other keys."""
    if not path.is_file():
        return None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        name, sep, value = line.partition("=")
        if not sep or name.strip() != key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        return value or None
    return None


def validate_test_database_url(url: str) -> None:
    """Reject any test URL that is not the local stockwise_test_db instance."""
    try:
        parsed = make_url(url)
    except Exception:
        raise UnsafeTestDatabaseError(
            "TEST_DATABASE_URL is not a valid database URL. "
            "Percent-encode special characters in the password."
        ) from None

    if parsed.drivername != EXPECTED_DRIVER:
        raise UnsafeTestDatabaseError(
            f"TEST_DATABASE_URL must use the '{EXPECTED_DRIVER}' driver."
        )

    if parsed.database != EXPECTED_DATABASE_NAME:
        raise UnsafeTestDatabaseError(
            f"TEST_DATABASE_URL must name the database '{EXPECTED_DATABASE_NAME}' exactly."
        )

    if parsed.username != EXPECTED_USER:
        raise UnsafeTestDatabaseError(
            f"TEST_DATABASE_URL must use the database user '{EXPECTED_USER}'."
        )

    host = (parsed.host or "").strip().lower()
    if host not in EXPECTED_HOSTS:
        raise UnsafeTestDatabaseError(
            "TEST_DATABASE_URL must connect to local PostgreSQL "
            "(localhost, 127.0.0.1 or ::1)."
        )

    if parsed.port != EXPECTED_PORT:
        raise UnsafeTestDatabaseError(
            f"TEST_DATABASE_URL must connect on port {EXPECTED_PORT}."
        )


def load_test_database_url() -> str:
    """Load and validate TEST_DATABASE_URL from the environment or .env.test.

    Precedence: process environment variable, then backend/.env.test.
    The development backend/.env DATABASE_URL is never used as a fallback.
    """
    url = os.environ.get("TEST_DATABASE_URL") or _read_env_file_value(
        TEST_ENV_FILE, "TEST_DATABASE_URL"
    )
    if not url:
        raise UnsafeTestDatabaseError(
            "TEST_DATABASE_URL is not set. Copy backend/.env.test.example to "
            "backend/.env.test and set TEST_DATABASE_URL, or export "
            "TEST_DATABASE_URL in the shell."
        )
    validate_test_database_url(url)
    return url


def _is_loopback_address(value: str | None) -> bool:
    """Return True only for a loopback IPv4/IPv6 server address."""
    if not value:
        return False
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        return False
    if address.is_loopback:
        return True
    mapped = getattr(address, "ipv4_mapped", None)
    return mapped is not None and mapped.is_loopback


def assert_connected_to_test_database(connection: Connection) -> None:
    """Confirm the open connection is the local stockwise_test_db as stockwise."""
    from sqlalchemy import text

    database_name = connection.execute(text("SELECT current_database()")).scalar_one()
    if database_name != EXPECTED_DATABASE_NAME:
        raise UnsafeTestDatabaseError(
            f"Refusing to continue: connected database is not '{EXPECTED_DATABASE_NAME}'."
        )

    connected_user = connection.execute(text("SELECT current_user")).scalar_one()
    if connected_user != EXPECTED_USER:
        raise UnsafeTestDatabaseError(
            f"Refusing to continue: connected user is not '{EXPECTED_USER}'."
        )

    server_port = connection.execute(text("SELECT inet_server_port()")).scalar_one()
    if str(server_port) != str(EXPECTED_PORT):
        raise UnsafeTestDatabaseError(
            f"Refusing to continue: connected PostgreSQL instance is not on port {EXPECTED_PORT}."
        )

    server_address = connection.execute(
        text("SELECT host(inet_server_addr())")
    ).scalar_one()
    if not _is_loopback_address(server_address):
        raise UnsafeTestDatabaseError(
            "Refusing to continue: connected PostgreSQL server is not a local loopback address."
        )
