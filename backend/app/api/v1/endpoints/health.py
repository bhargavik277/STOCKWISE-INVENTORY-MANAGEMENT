from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import engine

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(request: Request, response: Response) -> dict:
    """Report API status and whether the PostgreSQL connection works."""
    settings = getattr(request.app.state, "settings", None) or get_settings()

    database_available = True
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        database_available = False

    if not database_available:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    # Always return the fields monitoring needs. Extra details are limited to
    # non-production environments.
    payload = {
        "status": "ok" if database_available else "error",
        "database": "connected" if database_available else "unavailable",
    }
    if not settings.is_production:
        payload.update(
            {
                "service": settings.APP_NAME,
                "version": settings.APP_VERSION,
                "environment": settings.ENVIRONMENT,
            }
        )
    return payload
