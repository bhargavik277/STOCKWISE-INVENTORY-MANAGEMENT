import ipaddress
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/.env, resolved from this file so the app works from any working directory.
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

MIN_JWT_SECRET_LENGTH = 32
MIN_JWT_SECRET_UNIQUE_CHARS = 8
ALLOWED_JWT_ALGORITHMS = frozenset({"HS256", "HS384", "HS512"})
MIN_ACCESS_TOKEN_EXPIRE_MINUTES = 5
MAX_ACCESS_TOKEN_EXPIRE_MINUTES = 1440
_WEAK_SECRET_MARKERS = (
    "replace",
    "changeme",
    "change-me",
    "change_me",
    "placeholder",
    "your-secret",
    "your_secret",
    "your-jwt",
    "your_jwt",
    "secret-key",
    "secret_key",
    "example",
    "password",
)


class Settings(BaseSettings):
    """Application settings loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Stockwise API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    # Database (required: set in .env)
    DATABASE_URL: str

    # CORS: comma-separated list of allowed frontend origins
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Authentication (required: set JWT_SECRET_KEY in .env)
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Public self-registration. Always false in production; may be true in
    # local development and isolated automated tests.
    ALLOW_PUBLIC_REGISTRATION: bool = True

    # Rate limiting. REDIS_URL is required in production. When it is empty in
    # local development and tests, the in-memory backend is used.
    REDIS_URL: str = ""
    RATE_LIMIT_REDIS_TIMEOUT_SECONDS: float = 0.5

    # Dedicated server-side HMAC secret for hashed email rate-limit keys.
    # Required in production. Never log this value.
    RATE_LIMIT_EMAIL_KEY_SECRET: str = ""

    # Comma-separated IPs/CIDRs of trusted reverse proxies. Empty means ignore
    # all forwarded headers. Wildcards are rejected. Verify the real proxy
    # behavior before setting this in production.
    TRUSTED_PROXY_IPS: str = ""

    @property
    def cors_origins(self) -> list[str]:
        """Return CORS_ORIGINS as a clean list of origins."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        """Return True only when ENVIRONMENT is production."""
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def trusted_proxy_ips(self) -> list[str]:
        """Return TRUSTED_PROXY_IPS as a clean list."""
        return [
            item.strip()
            for item in self.TRUSTED_PROXY_IPS.split(",")
            if item.strip()
        ]

    @property
    def rate_limit_email_key_secret(self) -> str:
        """Return the dedicated HMAC secret (local dev derives a fallback)."""
        if self.RATE_LIMIT_EMAIL_KEY_SECRET:
            return self.RATE_LIMIT_EMAIL_KEY_SECRET
        return f"stockwise-dev-rate-limit:{self.JWT_SECRET_KEY}"


def _format_validation_error(exc: ValidationError) -> str:
    """Build a safe error message from field names and messages only.

    Submitted values are never included so secret inputs cannot leak.
    """
    parts = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", ()))
        message = error.get("msg", "Invalid value.")
        parts.append(f"{location}: {message}" if location else message)
    return "; ".join(parts) or "Invalid configuration."


def _normalize_hostname(hostname: str) -> str:
    return hostname.rstrip(".").lower()


def _address_from_host(
    hostname: str,
) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        return address.ipv4_mapped
    return address


def _is_loopback_hostname(hostname: str) -> bool:
    normalized = _normalize_hostname(hostname)
    if normalized == "localhost":
        return True
    address = _address_from_host(normalized)
    return address is not None and address.is_loopback


def _is_local_or_loopback_hostname(hostname: str) -> bool:
    normalized = _normalize_hostname(hostname)
    if normalized == "localhost" or normalized.endswith(".localhost"):
        return True
    address = _address_from_host(normalized)
    return address is not None and (address.is_loopback or address.is_unspecified)


def validate_settings(settings: Settings) -> None:
    """Apply environment defaults and reject unsafe configuration.

    Every error message is fixed text and never includes a secret value.
    """
    if settings.is_production:
        if "ALLOW_PUBLIC_REGISTRATION" not in settings.model_fields_set:
            settings.ALLOW_PUBLIC_REGISTRATION = False
        elif settings.ALLOW_PUBLIC_REGISTRATION:
            raise RuntimeError(
                "ALLOW_PUBLIC_REGISTRATION must be false in production."
            )

    secret = settings.JWT_SECRET_KEY
    if len(secret) < MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            "JWT_SECRET_KEY is too short. Use a random value with at least "
            f"{MIN_JWT_SECRET_LENGTH} characters."
        )
    if any(marker in secret.lower() for marker in _WEAK_SECRET_MARKERS):
        raise RuntimeError(
            "JWT_SECRET_KEY uses a placeholder value. Set a strong random secret."
        )
    if len(set(secret)) < MIN_JWT_SECRET_UNIQUE_CHARS:
        raise RuntimeError(
            "JWT_SECRET_KEY is too weak. Set a strong random secret."
        )

    if settings.JWT_ALGORITHM not in ALLOWED_JWT_ALGORITHMS:
        raise RuntimeError(
            "JWT_ALGORITHM must be one of HS256, HS384 or HS512."
        )

    expire_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES
    if expire_minutes <= 0:
        raise RuntimeError(
            "ACCESS_TOKEN_EXPIRE_MINUTES must be greater than zero."
        )
    if settings.is_production and not (
        MIN_ACCESS_TOKEN_EXPIRE_MINUTES
        <= expire_minutes
        <= MAX_ACCESS_TOKEN_EXPIRE_MINUTES
    ):
        raise RuntimeError(
            "ACCESS_TOKEN_EXPIRE_MINUTES must be between "
            f"{MIN_ACCESS_TOKEN_EXPIRE_MINUTES} and "
            f"{MAX_ACCESS_TOKEN_EXPIRE_MINUTES} minutes in production."
        )

    email_key_secret = settings.RATE_LIMIT_EMAIL_KEY_SECRET
    if email_key_secret:
        if len(email_key_secret) < MIN_JWT_SECRET_LENGTH:
            raise RuntimeError(
                "RATE_LIMIT_EMAIL_KEY_SECRET is too short. Use at least "
                f"{MIN_JWT_SECRET_LENGTH} characters."
            )
        if any(
            marker in email_key_secret.lower() for marker in _WEAK_SECRET_MARKERS
        ):
            raise RuntimeError(
                "RATE_LIMIT_EMAIL_KEY_SECRET uses a placeholder value. Set a "
                "strong random secret."
            )
        if len(set(email_key_secret)) < MIN_JWT_SECRET_UNIQUE_CHARS:
            raise RuntimeError(
                "RATE_LIMIT_EMAIL_KEY_SECRET is too weak. Set a strong random "
                "secret."
            )
    elif settings.is_production:
        raise RuntimeError(
            "RATE_LIMIT_EMAIL_KEY_SECRET is required in production."
        )

    if (
        settings.is_production
        and email_key_secret
        and email_key_secret == secret
    ):
        raise RuntimeError(
            "JWT_SECRET_KEY and RATE_LIMIT_EMAIL_KEY_SECRET must be "
            "different in production."
        )

    if settings.is_production and settings.DEBUG:
        raise RuntimeError("DEBUG must be false in production.")

    origins = settings.cors_origins
    if any("*" in origin for origin in origins):
        raise RuntimeError(
            "CORS_ORIGINS must list explicit origins and must not contain a "
            "wildcard."
        )
    if settings.is_production and not origins:
        raise RuntimeError("CORS_ORIGINS is required in production.")
    for origin in origins:
        if origin.strip().lower() == "null":
            raise RuntimeError("CORS_ORIGINS must not contain a null origin.")
        try:
            parsed_origin = urlsplit(origin)
            # Accessing .port also validates a malformed port value.
            parsed_origin.port
        except ValueError:
            raise RuntimeError(
                "CORS_ORIGINS must list valid origins with a scheme and host "
                "and no path or credentials."
            ) from None
        origin_scheme = parsed_origin.scheme.lower()
        origin_host = parsed_origin.hostname
        if (
            origin_scheme not in {"http", "https"}
            or not origin_host
            or parsed_origin.username
            or parsed_origin.password
            or parsed_origin.path not in {"", "/"}
            or parsed_origin.query
            or parsed_origin.fragment
        ):
            raise RuntimeError(
                "CORS_ORIGINS must list valid origins with a scheme and host "
                "and no path or credentials."
            )
        if settings.is_production:
            if origin_scheme != "https":
                raise RuntimeError(
                    "CORS_ORIGINS must use https origins in production."
                )
            if parsed_origin.path:
                raise RuntimeError(
                    "CORS_ORIGINS must list origins without a path."
                )
            if _is_local_or_loopback_hostname(origin_host):
                raise RuntimeError(
                    "CORS_ORIGINS must not include localhost or loopback "
                    "origins in production."
                )

    if "*" in settings.TRUSTED_PROXY_IPS:
        raise RuntimeError(
            "TRUSTED_PROXY_IPS must list explicit IP addresses or networks and "
            "must not contain a wildcard."
        )
    for entry in settings.trusted_proxy_ips:
        try:
            network = ipaddress.ip_network(entry, strict=False)
        except ValueError:
            raise RuntimeError(
                "TRUSTED_PROXY_IPS contains an invalid IP address or network."
            ) from None
        if network.prefixlen == 0:
            raise RuntimeError(
                "TRUSTED_PROXY_IPS must not trust all addresses; prefix length "
                "zero is not allowed."
            )

    if settings.RATE_LIMIT_REDIS_TIMEOUT_SECONDS <= 0:
        raise RuntimeError(
            "RATE_LIMIT_REDIS_TIMEOUT_SECONDS must be greater than zero."
        )

    redis_url = settings.REDIS_URL.strip()
    if redis_url:
        try:
            parsed = urlsplit(redis_url)
            # Accessing .port also validates a malformed port value.
            parsed.port
        except ValueError:
            raise RuntimeError("REDIS_URL is not a valid URL.") from None
        scheme = parsed.scheme.lower()
        if scheme not in {"redis", "rediss"} or not parsed.hostname:
            raise RuntimeError(
                "REDIS_URL must use the redis:// or rediss:// scheme and "
                "include a host."
            )
        if (
            settings.is_production
            and scheme == "redis"
            and parsed.hostname
            and not _is_loopback_hostname(parsed.hostname)
        ):
            raise RuntimeError(
                "REDIS_URL must use rediss:// for remote hosts in production."
            )
    if settings.is_production and not redis_url:
        raise RuntimeError("REDIS_URL is required in production.")


@lru_cache
def get_settings() -> Settings:
    """Load and validate settings once and reuse them."""
    try:
        settings = Settings()
    except ValidationError as exc:
        # Suppress the original exception so input values never appear in errors.
        raise RuntimeError(_format_validation_error(exc)) from None
    validate_settings(settings)
    return settings
