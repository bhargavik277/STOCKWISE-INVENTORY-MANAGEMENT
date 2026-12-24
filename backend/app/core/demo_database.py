"""Safety helpers for the isolated local Stockwise demo database.

The demo backend and demo migrations must use a dedicated DEMO_DATABASE_URL.
These helpers fail closed (raise before any connection is opened, or before any
server or migration writes) when the URL is missing, malformed, or does not
point at the expected local PostgreSQL demo database as role stockwise_demo.

Error messages never include the URL, user name, or password.
"""

from __future__ import annotations

import ipaddress
import os
from pathlib import Path

from sqlalchemy.engine import Connection, make_url

# backend/.env.demo, resolved from this file so it works from any directory.
DEMO_ENV_FILE = Path(__file__).resolve().parents[2] / ".env.demo"

EXPECTED_DATABASE_NAME = "stockwise_demo_db"
EXPECTED_USER = "stockwise_demo"
EXPECTED_DRIVER = "postgresql+psycopg"
EXPECTED_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
EXPECTED_PORT = 5432

DEMO_BACKEND_HOST = "127.0.0.1"
DEMO_BACKEND_PORT = 8002


class UnsafeDemoDatabaseError(RuntimeError):
    """Raised when the demo database configuration is missing or unsafe."""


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


def validate_demo_database_url(url: str) -> None:
    """Reject any demo URL that is not the local stockwise_demo_db instance."""
    try:
        parsed = make_url(url)
    except Exception:
        raise UnsafeDemoDatabaseError(
            "DEMO_DATABASE_URL is not a valid database URL. "
            "Percent-encode special characters in the password."
        ) from None

    if parsed.drivername != EXPECTED_DRIVER:
        raise UnsafeDemoDatabaseError(
            f"DEMO_DATABASE_URL must use the '{EXPECTED_DRIVER}' driver."
        )

    if parsed.database != EXPECTED_DATABASE_NAME:
        raise UnsafeDemoDatabaseError(
            f"DEMO_DATABASE_URL must name the database '{EXPECTED_DATABASE_NAME}' exactly."
        )

    if parsed.username != EXPECTED_USER:
        raise UnsafeDemoDatabaseError(
            f"DEMO_DATABASE_URL must use the database user '{EXPECTED_USER}'."
        )

    host = (parsed.host or "").strip().lower()
    if host not in EXPECTED_HOSTS:
        raise UnsafeDemoDatabaseError(
            "DEMO_DATABASE_URL must connect to local PostgreSQL "
            "(localhost, 127.0.0.1 or ::1)."
        )

    if parsed.port != EXPECTED_PORT:
        raise UnsafeDemoDatabaseError(
            f"DEMO_DATABASE_URL must connect on port {EXPECTED_PORT}."
        )


def load_demo_database_url() -> str:
    """Load and validate DEMO_DATABASE_URL from the environment or .env.demo.

    Precedence: process environment variable, then backend/.env.demo.
    The development backend/.env DATABASE_URL is never used as a fallback.
    """
    url = os.environ.get("DEMO_DATABASE_URL") or _read_env_file_value(
        DEMO_ENV_FILE, "DEMO_DATABASE_URL"
    )
    if not url:
        raise UnsafeDemoDatabaseError(
            "DEMO_DATABASE_URL is not set. Copy backend/.env.demo.example to "
            "backend/.env.demo and set DEMO_DATABASE_URL, or export "
            "DEMO_DATABASE_URL in the shell."
        )
    validate_demo_database_url(url)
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


def assert_connected_to_demo_database(connection: Connection) -> None:
    """Confirm the open connection is local stockwise_demo_db as stockwise_demo."""
    from sqlalchemy import text

    database_name = connection.execute(text("SELECT current_database()")).scalar_one()
    if database_name != EXPECTED_DATABASE_NAME:
        raise UnsafeDemoDatabaseError(
            f"Refusing to continue: connected database is not '{EXPECTED_DATABASE_NAME}'."
        )

    connected_user = connection.execute(text("SELECT current_user")).scalar_one()
    if connected_user != EXPECTED_USER:
        raise UnsafeDemoDatabaseError(
            f"Refusing to continue: connected user is not '{EXPECTED_USER}'."
        )

    server_port = connection.execute(text("SELECT inet_server_port()")).scalar_one()
    if str(server_port) != str(EXPECTED_PORT):
        raise UnsafeDemoDatabaseError(
            f"Refusing to continue: connected PostgreSQL instance is not on port {EXPECTED_PORT}."
        )

    server_address = connection.execute(
        text("SELECT host(inet_server_addr())")
    ).scalar_one()
    if not _is_loopback_address(server_address):
        raise UnsafeDemoDatabaseError(
            "Refusing to continue: connected PostgreSQL server is not a local loopback address."
        )
