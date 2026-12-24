"""Isolated demo backend launcher on 127.0.0.1:8002.

Validates DEMO_DATABASE_URL and verifies the live PostgreSQL connection
identity (stockwise_demo_db as stockwise_demo on localhost:5432) before
importing app.db.session or starting Uvicorn.

Usage (from backend/):
    python -m app.demo_server
"""

from __future__ import annotations

import os
from collections.abc import Callable

from sqlalchemy import create_engine

from app.core.demo_database import (
    DEMO_BACKEND_HOST,
    DEMO_BACKEND_PORT,
    assert_connected_to_demo_database,
    load_demo_database_url,
)

DEMO_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:5174",
    "http://127.0.0.1:5174",
)


def _preflight_demo_connection(demo_url: str) -> None:
    """Open a short-lived connection to verify the demo DB identity."""
    engine = create_engine(
        demo_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )
    try:
        with engine.connect() as connection:
            assert_connected_to_demo_database(connection)
    finally:
        engine.dispose()


def _configure_demo_cors() -> None:
    """Allow the isolated demo frontend origins for this demo process only."""
    existing = [
        origin.strip()
        for origin in os.environ.get("CORS_ORIGINS", "").split(",")
        if origin.strip()
    ]
    merged = list(dict.fromkeys([*existing, *DEMO_CORS_ORIGINS]))
    os.environ["CORS_ORIGINS"] = ",".join(merged)


def launch_demo_server(
    *,
    preflight_fn: Callable[[str], None] = _preflight_demo_connection,
    run_server: Callable[..., None] | None = None,
) -> None:
    """Validate demo config, verify DB identity, and start Uvicorn on 127.0.0.1:8002."""
    demo_url = load_demo_database_url()
    preflight_fn(demo_url)

    # Set DATABASE_URL and demo CORS origins for this process only before
    # app.core.config / app.db.session are imported.
    os.environ["DATABASE_URL"] = demo_url
    os.environ.setdefault("ENVIRONMENT", "development")
    _configure_demo_cors()

    from app.core.config import get_settings

    get_settings.cache_clear()

    if run_server is None:
        import uvicorn

        run_server = uvicorn.run

    run_server(
        "app.main:app",
        host=DEMO_BACKEND_HOST,
        port=DEMO_BACKEND_PORT,
    )


def main() -> int:
    launch_demo_server()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
