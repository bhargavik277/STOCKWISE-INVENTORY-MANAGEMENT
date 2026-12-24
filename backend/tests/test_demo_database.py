"""Isolated unit tests for demo database safety guards and launcher.

These tests never connect to PostgreSQL (stockwise_demo_db, stockwise_test_db,
stockwise_db, or inkspire_db).
"""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from fastapi.testclient import TestClient

from app.core import demo_database
from app.core.config import get_settings
from app.core.demo_database import (
    DEMO_BACKEND_HOST,
    DEMO_BACKEND_PORT,
    UnsafeDemoDatabaseError,
    assert_connected_to_demo_database,
    load_demo_database_url,
    validate_demo_database_url,
)
from app.demo_server import DEMO_CORS_ORIGINS, launch_demo_server
from app.main import create_app

VALID_DEMO_SECRET = "DemoSecretPass99"
VALID_LOCALHOST_URL = (
    f"postgresql+psycopg://stockwise_demo:{VALID_DEMO_SECRET}@localhost:5432/stockwise_demo_db"
)


class _FakeScalarResult:
    def __init__(self, value: object) -> None:
        self._value = value

    def scalar_one(self) -> object:
        return self._value


def _mock_connection(
    *,
    database: str = "stockwise_demo_db",
    user: str = "stockwise_demo",
    port: int = 5432,
    host_addr: str | None = "127.0.0.1",
) -> MagicMock:
    conn = MagicMock()
    conn.execute.side_effect = [
        _FakeScalarResult(database),
        _FakeScalarResult(user),
        _FakeScalarResult(port),
        _FakeScalarResult(host_addr),
    ]
    return conn


# --- validate_demo_database_url ---


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "[::1]"])
def test_validate_demo_database_url_accepts_expected_local_urls(host: str) -> None:
    url = f"postgresql+psycopg://stockwise_demo:{VALID_DEMO_SECRET}@{host}:5432/stockwise_demo_db"
    validate_demo_database_url(url)


@pytest.mark.parametrize(
    "bad_db",
    ["stockwise_db", "stockwise_test_db", "inkspire_db", "postgres", ""],
)
def test_validate_demo_database_url_rejects_other_databases(bad_db: str) -> None:
    url = f"postgresql+psycopg://stockwise_demo:{VALID_DEMO_SECRET}@localhost:5432/{bad_db}"
    with pytest.raises(UnsafeDemoDatabaseError, match="stockwise_demo_db") as exc:
        validate_demo_database_url(url)
    assert VALID_DEMO_SECRET not in str(exc.value)


@pytest.mark.parametrize(
    "bad_user",
    ["stockwise", "postgres", "admin", "inkspire", ""],
)
def test_validate_demo_database_url_rejects_other_users(bad_user: str) -> None:
    url = f"postgresql+psycopg://{bad_user}:{VALID_DEMO_SECRET}@localhost:5432/stockwise_demo_db"
    with pytest.raises(UnsafeDemoDatabaseError, match="stockwise_demo") as exc:
        validate_demo_database_url(url)
    assert VALID_DEMO_SECRET not in str(exc.value)


@pytest.mark.parametrize(
    "bad_driver",
    ["postgresql", "postgresql+psycopg2", "sqlite", "mysql+pymysql"],
)
def test_validate_demo_database_url_rejects_wrong_driver(bad_driver: str) -> None:
    url = f"{bad_driver}://stockwise_demo:{VALID_DEMO_SECRET}@localhost:5432/stockwise_demo_db"
    with pytest.raises(UnsafeDemoDatabaseError, match="postgresql\\+psycopg") as exc:
        validate_demo_database_url(url)
    assert VALID_DEMO_SECRET not in str(exc.value)


@pytest.mark.parametrize(
    "bad_host",
    ["db.example.com", "192.168.1.50", "10.0.0.5", "0.0.0.0", ""],
)
def test_validate_demo_database_url_rejects_non_localhost(bad_host: str) -> None:
    url = f"postgresql+psycopg://stockwise_demo:{VALID_DEMO_SECRET}@{bad_host}:5432/stockwise_demo_db"
    with pytest.raises(UnsafeDemoDatabaseError, match="local PostgreSQL") as exc:
        validate_demo_database_url(url)
    assert VALID_DEMO_SECRET not in str(exc.value)


@pytest.mark.parametrize("port_part", [":5433", ":8002", ""])
def test_validate_demo_database_url_rejects_wrong_or_missing_port(port_part: str) -> None:
    url = f"postgresql+psycopg://stockwise_demo:{VALID_DEMO_SECRET}@localhost{port_part}/stockwise_demo_db"
    with pytest.raises(UnsafeDemoDatabaseError, match="5432") as exc:
        validate_demo_database_url(url)
    assert VALID_DEMO_SECRET not in str(exc.value)


def test_validate_demo_database_url_rejects_malformed_url_without_leaking_secret() -> None:
    bad_url = f"not a url {VALID_DEMO_SECRET} ://"
    with pytest.raises(UnsafeDemoDatabaseError, match="not a valid database URL") as exc:
        validate_demo_database_url(bad_url)
    assert VALID_DEMO_SECRET not in str(exc.value)


# --- load_demo_database_url ---


def test_load_demo_database_url_prefers_env_over_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env.demo"
    env_file.write_text(
        f"DEMO_DATABASE_URL=postgresql+psycopg://stockwise_demo:{VALID_DEMO_SECRET}@127.0.0.1:5432/stockwise_demo_db\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(demo_database, "DEMO_ENV_FILE", env_file)
    monkeypatch.setenv("DEMO_DATABASE_URL", VALID_LOCALHOST_URL)

    assert load_demo_database_url() == VALID_LOCALHOST_URL


def test_load_demo_database_url_reads_demo_env_file_when_env_unset(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env.demo"
    env_file.write_text(
        "# comment\n"
        f"export DEMO_DATABASE_URL='{VALID_LOCALHOST_URL}'\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(demo_database, "DEMO_ENV_FILE", env_file)
    monkeypatch.delenv("DEMO_DATABASE_URL", raising=False)

    assert load_demo_database_url() == VALID_LOCALHOST_URL


def test_load_demo_database_url_never_falls_back_to_database_url(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    missing_file = tmp_path / ".env.demo"
    monkeypatch.setattr(demo_database, "DEMO_ENV_FILE", missing_file)
    monkeypatch.delenv("DEMO_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://stockwise:Pass123@localhost:5432/stockwise_db",
    )

    with pytest.raises(UnsafeDemoDatabaseError, match="DEMO_DATABASE_URL is not set"):
        load_demo_database_url()


# --- assert_connected_to_demo_database ---


@pytest.mark.parametrize("host_addr", ["127.0.0.1", "::1", "::ffff:127.0.0.1"])
def test_assert_connected_to_demo_database_accepts_expected_identity(
    host_addr: str,
) -> None:
    conn = _mock_connection(host_addr=host_addr)
    assert_connected_to_demo_database(conn)


@pytest.mark.parametrize("bad_db", ["stockwise_db", "stockwise_test_db", "inkspire_db"])
def test_assert_connected_to_demo_database_rejects_other_databases(bad_db: str) -> None:
    conn = _mock_connection(database=bad_db)
    with pytest.raises(UnsafeDemoDatabaseError, match="stockwise_demo_db"):
        assert_connected_to_demo_database(conn)


def test_assert_connected_to_demo_database_rejects_wrong_user() -> None:
    conn = _mock_connection(user="stockwise")
    with pytest.raises(UnsafeDemoDatabaseError, match="stockwise_demo"):
        assert_connected_to_demo_database(conn)


def test_assert_connected_to_demo_database_rejects_wrong_port() -> None:
    conn = _mock_connection(port=5433)
    with pytest.raises(UnsafeDemoDatabaseError, match="5432"):
        assert_connected_to_demo_database(conn)


@pytest.mark.parametrize("bad_addr", ["10.0.0.5", "192.168.1.20", None, "not-an-ip"])
def test_assert_connected_to_demo_database_rejects_non_loopback_address(
    bad_addr: str | None,
) -> None:
    conn = _mock_connection(host_addr=bad_addr)
    with pytest.raises(UnsafeDemoDatabaseError, match="loopback"):
        assert_connected_to_demo_database(conn)


# --- demo_server launcher ---


def test_launch_demo_server_validates_preflight_and_binds_8002(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEMO_DATABASE_URL", VALID_LOCALHOST_URL)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://stockwise:Pass123@localhost:5432/stockwise_db",
    )

    calls: list[tuple[str, object]] = []

    def fake_preflight(url: str) -> None:
        calls.append(("preflight", url))

    def fake_run_server(app_path: str, *, host: str, port: int) -> None:
        calls.append(("uvicorn", (app_path, host, port)))

    launch_demo_server(preflight_fn=fake_preflight, run_server=fake_run_server)

    assert calls == [
        ("preflight", VALID_LOCALHOST_URL),
        ("uvicorn", ("app.main:app", DEMO_BACKEND_HOST, DEMO_BACKEND_PORT)),
    ]
    assert DEMO_BACKEND_HOST == "127.0.0.1"
    assert DEMO_BACKEND_PORT == 8002
    assert os.environ["DATABASE_URL"] == VALID_LOCALHOST_URL
    configured_origins = os.environ["CORS_ORIGINS"].split(",")
    for origin in DEMO_CORS_ORIGINS:
        assert origin in configured_origins


def test_demo_cors_allows_demo_origins_and_rejects_unapproved_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEMO_DATABASE_URL", VALID_LOCALHOST_URL)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "9f8e7d6c5b4a392817263544536271809abcdef0123456",
    )

    def fake_run_server(*_args: object, **_kwargs: object) -> None:
        return None

    launch_demo_server(preflight_fn=lambda _url: None, run_server=fake_run_server)
    get_settings.cache_clear()
    demo_app = create_app(get_settings())
    client = TestClient(demo_app)

    for allowed_origin in ("http://localhost:5174", "http://127.0.0.1:5174"):
        preflight = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": allowed_origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == allowed_origin
        assert preflight.headers.get("access-control-allow-credentials") is None

    disallowed = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://evil.example.com:5174",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert disallowed.status_code == 400
    assert "access-control-allow-origin" not in disallowed.headers


def test_launch_demo_server_fails_closed_when_preflight_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEMO_DATABASE_URL", VALID_LOCALHOST_URL)
    server_called = False

    def bad_preflight(_url: str) -> None:
        raise UnsafeDemoDatabaseError("Refusing to continue.")

    def fake_run_server(*_args: object, **_kwargs: object) -> None:
        nonlocal server_called
        server_called = True

    with pytest.raises(UnsafeDemoDatabaseError, match="Refusing to continue"):
        launch_demo_server(preflight_fn=bad_preflight, run_server=fake_run_server)

    assert not server_called


# --- Alembic env.py demo mode ---


def test_alembic_env_supports_demo_mode_without_breaking_test_or_default() -> None:
    env_text = (
        Path(__file__).resolve().parents[1] / "migrations" / "env.py"
    ).read_text(encoding="utf-8")
    assert 'elif x_database == "demo":' in env_text
    assert "load_demo_database_url()" in env_text
    assert "assert_connected_to_demo_database(connection)" in env_text
    assert 'elif x_database == "test":' in env_text
    assert "load_test_database_url()" in env_text
    assert "assert_connected_to_test_database(connection)" in env_text
