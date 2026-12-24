import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings, validate_settings
from app.core.rate_limit import (
    RATE_LIMIT_DETAIL,
    RateLimitExceeded,
    build_rate_limiter,
)

logger = logging.getLogger(__name__)

# Methods and headers used by the Stockwise frontend.
CORS_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]
CORS_HEADERS = ["Accept", "Authorization", "Content-Type"]


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory: sets up middleware and routes."""
    settings = settings or get_settings()
    validate_settings(settings)

    production = settings.is_production
    docs_url = None if production else "/docs"
    redoc_url = None if production else "/redoc"
    openapi_url = None if production else "/openapi.json"

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
    )
    app.state.settings = settings
    app.state.rate_limiter = build_rate_limiter(
        redis_url=settings.REDIS_URL,
        redis_timeout_seconds=settings.RATE_LIMIT_REDIS_TIMEOUT_SECONDS,
    )
    if production and not settings.trusted_proxy_ips:
        logger.warning(
            "trusted_proxy_ips_not_configured forwarded_headers_ignored=true"
        )

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(
        _request: Request, exc: RateLimitExceeded
    ) -> JSONResponse:
        return JSONResponse(
            status_code=429,
            content={"detail": RATE_LIMIT_DETAIL},
            headers={
                "Retry-After": str(exc.retry_after),
                "Cache-Control": "no-store",
            },
        )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,  # Authentication uses Bearer tokens, not cookies.
        allow_methods=CORS_METHODS,
        allow_headers=CORS_HEADERS,
    )

    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        payload = {
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "health": f"{settings.API_V1_PREFIX}/health",
        }
        if not production:
            payload["docs"] = docs_url
        return payload

    return app


app = create_app()
