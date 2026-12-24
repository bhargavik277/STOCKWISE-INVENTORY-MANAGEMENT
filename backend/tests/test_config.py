from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.endpoints import health as health_endpoint
from app.core.config import Settings, get_settings, validate_settings
from app.main import create_app

STRONG_SECRET = "r7Kp2Xm9Qv4Lz8Nw3Tc6Yh1Bs5Jd0Fa2Gu7Ee9Ro4Ui8Pa3Wx6Zc"
STRONG_HMAC_SECRET = "h4Mp8Qw2Er6Ty1Ui9Op3As7Df5Gh0Jk2Lz6Xc8Vb4Nm9Qw2E"


def set_valid_env(monkeypatch: pytest.MonkeyPatch, **overrides: str) -> None:
    values = {
        "ENVIRONMENT": "development",
        "DEBUG": "false",
        "JWT_ALGORITHM": "HS256",
        "JWT_SECRET_KEY": STRONG_SECRET,
        "CORS_ORIGINS": "http://localhost:5173",
        "ALLOW_PUBLIC_REGISTRATION": "true",
        "REDIS_URL": "",
        "RATE_LIMIT_EMAIL_KEY_SECRET": STRONG_HMAC_SECRET,
    }
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setenv(key, value)


def make_app(monkeypatch: pytest.MonkeyPatch, **overrides: str):
    set_valid_env(monkeypatch, **overrides)
    return create_app(get_settings())


# --- Configuration validation ---


def test_development_settings_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    set_valid_env(monkeypatch)

    settings = get_settings()

    assert settings.is_production is False
    assert settings.ALLOW_PUBLIC_REGISTRATION is True
    assert settings.cors_origins == ["http://localhost:5173"]
    assert settings.JWT_ALGORITHM == "HS256"


@pytest.mark.parametrize("algorithm", ["HS256", "HS384", "HS512"])
def test_allowed_jwt_algorithms_accepted(
    monkeypatch: pytest.MonkeyPatch, algorithm: str
) -> None:
    set_valid_env(monkeypatch, JWT_ALGORITHM=algorithm)

    assert get_settings().JWT_ALGORITHM == algorithm


@pytest.mark.parametrize("algorithm", ["none", "RS256", "HS255"])
def test_invalid_jwt_algorithm_rejected(
    monkeypatch: pytest.MonkeyPatch, algorithm: str
) -> None:
    set_valid_env(monkeypatch, JWT_ALGORITHM=algorithm)

    with pytest.raises(RuntimeError, match="HS256, HS384 or HS512") as exc:
        get_settings()

    assert algorithm not in str(exc.value)


def test_short_jwt_secret_rejected_without_echoing_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "shortSecret123"
    set_valid_env(monkeypatch, JWT_SECRET_KEY=secret)

    with pytest.raises(RuntimeError, match="too short") as exc:
        get_settings()

    assert secret not in str(exc.value)


@pytest.mark.parametrize(
    "secret",
    [
        "replace-with-a-long-random-string",
        "changeme-changeme-changeme-changeme",
    ],
)
def test_placeholder_jwt_secret_rejected_without_echoing_value(
    monkeypatch: pytest.MonkeyPatch, secret: str
) -> None:
    set_valid_env(monkeypatch, JWT_SECRET_KEY=secret)

    with pytest.raises(RuntimeError, match="placeholder") as exc:
        get_settings()

    assert secret not in str(exc.value)


def test_low_variety_jwt_secret_rejected_without_echoing_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "a" * 48
    set_valid_env(monkeypatch, JWT_SECRET_KEY=secret)

    with pytest.raises(RuntimeError, match="too weak") as exc:
        get_settings()

    assert secret not in str(exc.value)


def test_debug_true_allowed_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    set_valid_env(monkeypatch, DEBUG="true")

    assert get_settings().DEBUG is True


def test_debug_true_rejected_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    set_valid_env(
        monkeypatch,
        ENVIRONMENT="production",
        DEBUG="true",
        CORS_ORIGINS="https://stockwise.example.com",
        ALLOW_PUBLIC_REGISTRATION="false",
    )

    with pytest.raises(RuntimeError, match="DEBUG must be false in production"):
        get_settings()


@pytest.mark.parametrize(
    "origin", ["*", "https://*.stockwise.example.com"]
)
def test_wildcard_cors_rejected_in_production(
    monkeypatch: pytest.MonkeyPatch, origin: str
) -> None:
    set_valid_env(
        monkeypatch,
        ENVIRONMENT="production",
        DEBUG="false",
        CORS_ORIGINS=origin,
        ALLOW_PUBLIC_REGISTRATION="false",
    )

    with pytest.raises(RuntimeError, match="wildcard") as exc:
        get_settings()

    assert origin not in str(exc.value)


@pytest.mark.parametrize(
    "origin", ["*", "http://*.localhost:5173"]
)
def test_wildcard_cors_rejected_in_development(
    monkeypatch: pytest.MonkeyPatch, origin: str
) -> None:
    set_valid_env(
        monkeypatch,
        ENVIRONMENT="development",
        CORS_ORIGINS=origin,
    )

    with pytest.raises(RuntimeError, match="wildcard"):
        get_settings()


def test_localhost_cors_origins_remain_valid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_valid_env(
        monkeypatch,
        CORS_ORIGINS="http://localhost:5173,http://127.0.0.1:5173",
    )

    assert get_settings().cors_origins == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def test_public_registration_defaults_to_false_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_valid_env(
        monkeypatch,
        ENVIRONMENT="production",
        DEBUG="false",
        CORS_ORIGINS="https://stockwise.example.com",
        REDIS_URL="redis://localhost:6379/0",
    )
    monkeypatch.delenv("ALLOW_PUBLIC_REGISTRATION", raising=False)

    assert get_settings().ALLOW_PUBLIC_REGISTRATION is False


def test_public_registration_true_rejected_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_valid_env(
        monkeypatch,
        ENVIRONMENT="production",
        DEBUG="false",
        CORS_ORIGINS="https://stockwise.example.com",
        ALLOW_PUBLIC_REGISTRATION="true",
    )

    with pytest.raises(
        RuntimeError, match="ALLOW_PUBLIC_REGISTRATION must be false in production"
    ):
        get_settings()


def test_valid_production_configuration_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_valid_env(
        monkeypatch,
        ENVIRONMENT="production",
        DEBUG="false",
        JWT_ALGORITHM="HS512",
        CORS_ORIGINS="https://app.stockwise.example,https://admin.stockwise.example",
        ALLOW_PUBLIC_REGISTRATION="false",
        REDIS_URL="redis://localhost:6379/0",
    )

    settings = get_settings()

    assert settings.is_production is True
    assert settings.ALLOW_PUBLIC_REGISTRATION is False
    assert settings.cors_origins == [
        "https://app.stockwise.example",
        "https://admin.stockwise.example",
    ]


def test_hmac_secret_required_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    set_valid_env(
        monkeypatch,
        ENVIRONMENT="production",
        DEBUG="false",
        CORS_ORIGINS="https://stockwise.example.com",
        ALLOW_PUBLIC_REGISTRATION="false",
        REDIS_URL="redis://localhost:6379/0",
        RATE_LIMIT_EMAIL_KEY_SECRET="",
    )

    with pytest.raises(
        RuntimeError, match="RATE_LIMIT_EMAIL_KEY_SECRET is required in production"
    ):
        get_settings()


def test_hmac_secret_quality_is_validated_without_echoing_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_secret = "short-secret"
    set_valid_env(monkeypatch, RATE_LIMIT_EMAIL_KEY_SECRET=bad_secret)

    with pytest.raises(RuntimeError, match="RATE_LIMIT_EMAIL_KEY_SECRET is too short") as exc:
        get_settings()

    assert bad_secret not in str(exc.value)

    set_valid_env(monkeypatch, RATE_LIMIT_EMAIL_KEY_SECRET="a" * 48)
    with pytest.raises(RuntimeError, match="RATE_LIMIT_EMAIL_KEY_SECRET is too weak"):
        get_settings()


def test_validate_settings_does_not_reveal_secret_in_error() -> None:
    secret = "tiny"
    settings = Settings(
        _env_file=None,
        DATABASE_URL="postgresql+psycopg://stockwise:test@localhost:5432/stockwise_test_db",
        JWT_SECRET_KEY=secret,
        ENVIRONMENT="development",
        DEBUG=False,
        CORS_ORIGINS="http://localhost:5173",
        ALLOW_PUBLIC_REGISTRATION=True,
    )

    with pytest.raises(RuntimeError) as exc:
        validate_settings(settings)

    assert secret not in str(exc.value)


# --- CORS ---


def test_cors_allows_configured_origin_without_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = make_app(monkeypatch)
    with TestClient(app) as client:
        response = client.get("/", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 200
    assert (
        response.headers.get("access-control-allow-origin")
        == "http://localhost:5173"
    )
    assert "access-control-allow-credentials" not in response.headers


def test_cors_rejects_unlisted_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    app = make_app(monkeypatch)
    with TestClient(app) as client:
        response = client.get("/", headers={"Origin": "https://evil.example"})

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_cors_preflight_allows_required_method_and_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = make_app(monkeypatch)
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization, content-type",
            },
        )

    assert response.status_code == 200
    assert (
        response.headers.get("access-control-allow-origin")
        == "http://localhost:5173"
    )
    assert "access-control-allow-credentials" not in response.headers
    methods = response.headers.get("access-control-allow-methods", "")
    assert "POST" in methods
    assert "TRACE" not in methods
    headers = response.headers.get("access-control-allow-headers", "").lower()
    assert "authorization" in headers
    assert "content-type" in headers


def test_cors_preflight_rejects_unneeded_method_and_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = make_app(monkeypatch)
    with TestClient(app) as client:
        bad_method = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "TRACE",
            },
        )
        bad_header = client.options(
            "/api/v1/auth/login",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "x-not-used",
            },
        )

    assert bad_method.status_code == 400
    assert bad_header.status_code == 400


# --- Production docs and health ---


def test_docs_available_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    app = make_app(monkeypatch)
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/redoc").status_code == 200
        assert client.get("/openapi.json").status_code == 200
        root = client.get("/").json()

    assert root["docs"] == "/docs"


def test_docs_disabled_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    app = make_app(
        monkeypatch,
        ENVIRONMENT="production",
        DEBUG="false",
        CORS_ORIGINS="https://stockwise.example.com",
        ALLOW_PUBLIC_REGISTRATION="false",
        REDIS_URL="redis://localhost:6379/0",
    )
    with TestClient(app) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        root = client.get("/").json()

    assert "docs" not in root
    assert root["health"] == "/api/v1/health"


class _HealthyConnection:
    def __enter__(self) -> "_HealthyConnection":
        return self

    def __exit__(self, *args: object) -> bool:
        return False

    def execute(self, statement: object) -> None:
        return None


class _UnavailableEngine:
    def connect(self) -> None:
        raise SQLAlchemyError("internal database failure detail")


def _use_healthy_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    connection = _HealthyConnection()
    monkeypatch.setattr(
        health_endpoint, "engine", SimpleNamespace(connect=lambda: connection)
    )


def _use_unavailable_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(health_endpoint, "engine", _UnavailableEngine())


def test_health_details_reduced_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = make_app(
        monkeypatch,
        ENVIRONMENT="production",
        DEBUG="false",
        CORS_ORIGINS="https://stockwise.example.com",
        ALLOW_PUBLIC_REGISTRATION="false",
        REDIS_URL="redis://localhost:6379/0",
    )
    _use_healthy_engine(monkeypatch)
    with TestClient(app) as client:
        healthy = client.get("/api/v1/health")
        _use_unavailable_engine(monkeypatch)
        unavailable = client.get("/api/v1/health")

    assert healthy.status_code == 200
    assert healthy.json() == {"status": "ok", "database": "connected"}
    assert unavailable.status_code == 503
    assert unavailable.json() == {"status": "error", "database": "unavailable"}
    assert "internal database failure detail" not in unavailable.text


def test_health_includes_details_in_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = make_app(monkeypatch)
    _use_healthy_engine(monkeypatch)
    with TestClient(app) as client:
        healthy = client.get("/api/v1/health")
        _use_unavailable_engine(monkeypatch)
        unavailable = client.get("/api/v1/health")

    assert healthy.status_code == 200
    healthy_body = healthy.json()
    assert healthy_body["status"] == "ok"
    assert healthy_body["database"] == "connected"
    assert {"status", "database", "service", "version", "environment"} <= set(
        healthy_body
    )
    assert unavailable.status_code == 503
    unavailable_body = unavailable.json()
    assert unavailable_body["status"] == "error"
    assert unavailable_body["database"] == "unavailable"
    assert {"status", "database", "service", "version", "environment"} <= set(
        unavailable_body
    )
    assert "internal database failure detail" not in unavailable.text


# --- Production configuration hardening ---


def set_production_env(monkeypatch: pytest.MonkeyPatch, **overrides: str) -> None:
    values = {
        "ENVIRONMENT": "production",
        "DEBUG": "false",
        "CORS_ORIGINS": "https://stockwise.example.com",
        "ALLOW_PUBLIC_REGISTRATION": "false",
        "REDIS_URL": "rediss://redis.example.com:6379/0",
    }
    values.update(overrides)
    set_valid_env(monkeypatch, **values)


def test_production_remote_redis_requires_tls(monkeypatch: pytest.MonkeyPatch) -> None:
    secret_url = "redis://user:supersecret@redis.example.com:6379/0"
    set_production_env(monkeypatch, REDIS_URL=secret_url)

    with pytest.raises(RuntimeError, match="rediss://") as exc:
        get_settings()

    assert "supersecret" not in str(exc.value)
    assert "redis.example.com" not in str(exc.value)


def test_production_remote_rediss_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    set_production_env(monkeypatch)

    assert get_settings().REDIS_URL.startswith("rediss://")


def test_production_loopback_redis_without_tls_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_production_env(monkeypatch, REDIS_URL="redis://localhost:6379/0")

    assert get_settings().is_production is True


def test_development_remote_redis_without_tls_accepted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_valid_env(monkeypatch, REDIS_URL="redis://redis.example.com:6379/0")

    assert get_settings().REDIS_URL == "redis://redis.example.com:6379/0"


@pytest.mark.parametrize(
    "origin",
    [
        "http://stockwise.example.com",
        "https://localhost",
        "https://localhost:5173",
        "https://app.localhost",
        "https://127.0.0.1",
        "https://127.0.0.1:5173",
        "https://[::1]:5173",
        "https://0.0.0.0",
        "null",
    ],
)
def test_production_cors_rejects_unsafe_origins(
    monkeypatch: pytest.MonkeyPatch, origin: str
) -> None:
    set_production_env(monkeypatch, CORS_ORIGINS=origin)

    with pytest.raises(RuntimeError, match="CORS_ORIGINS") as exc:
        get_settings()

    if origin != "null":
        assert origin not in str(exc.value)


def test_production_requires_explicit_cors_origins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_production_env(monkeypatch, CORS_ORIGINS="")

    with pytest.raises(RuntimeError, match="CORS_ORIGINS is required in production"):
        get_settings()


def test_production_cors_rejects_origin_path(monkeypatch: pytest.MonkeyPatch) -> None:
    set_production_env(monkeypatch, CORS_ORIGINS="https://stockwise.example.com/")

    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        get_settings()


def test_identical_secrets_rejected_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_production_env(
        monkeypatch,
        JWT_SECRET_KEY=STRONG_SECRET,
        RATE_LIMIT_EMAIL_KEY_SECRET=STRONG_SECRET,
    )

    with pytest.raises(RuntimeError, match="must be different") as exc:
        get_settings()

    assert STRONG_SECRET not in str(exc.value)


def test_identical_secrets_allowed_in_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_valid_env(
        monkeypatch,
        JWT_SECRET_KEY=STRONG_SECRET,
        RATE_LIMIT_EMAIL_KEY_SECRET=STRONG_SECRET,
    )

    assert get_settings().is_production is False


@pytest.mark.parametrize("minutes", ["0", "-1", "-30"])
def test_non_positive_token_lifetime_rejected(
    monkeypatch: pytest.MonkeyPatch, minutes: str
) -> None:
    set_valid_env(monkeypatch, ACCESS_TOKEN_EXPIRE_MINUTES=minutes)

    with pytest.raises(RuntimeError, match="ACCESS_TOKEN_EXPIRE_MINUTES"):
        get_settings()


@pytest.mark.parametrize("minutes", ["1", "4", "1441", "100000"])
def test_production_token_lifetime_outside_range_rejected(
    monkeypatch: pytest.MonkeyPatch, minutes: str
) -> None:
    set_production_env(monkeypatch, ACCESS_TOKEN_EXPIRE_MINUTES=minutes)

    with pytest.raises(
        RuntimeError, match="ACCESS_TOKEN_EXPIRE_MINUTES must be between"
    ):
        get_settings()


@pytest.mark.parametrize("minutes", ["5", "30", "1440"])
def test_production_token_lifetime_in_range_accepted(
    monkeypatch: pytest.MonkeyPatch, minutes: str
) -> None:
    set_production_env(monkeypatch, ACCESS_TOKEN_EXPIRE_MINUTES=minutes)

    assert get_settings().ACCESS_TOKEN_EXPIRE_MINUTES == int(minutes)


def test_development_token_lifetime_positive_values_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_valid_env(monkeypatch, ACCESS_TOKEN_EXPIRE_MINUTES="1")

    assert get_settings().ACCESS_TOKEN_EXPIRE_MINUTES == 1


# --- Security headers ---


def test_security_headers_added_in_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = make_app(monkeypatch)
    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert (
        response.headers.get("referrer-policy")
        == "strict-origin-when-cross-origin"
    )
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("permissions-policy") == (
        "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
    )
    assert "strict-transport-security" not in response.headers


def test_security_headers_hsts_only_for_production_https(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def production_app():
        set_production_env(monkeypatch)
        return create_app(get_settings())

    with TestClient(production_app()) as http_client:
        http_response = http_client.get("/")
    with TestClient(production_app(), base_url="https://testserver") as https_client:
        https_response = https_client.get("/")

    assert "strict-transport-security" not in http_response.headers
    assert https_response.headers.get("strict-transport-security") == (
        "max-age=31536000; includeSubDomains"
    )
    assert https_response.headers.get("x-content-type-options") == "nosniff"
    assert https_response.headers.get("x-frame-options") == "DENY"


def test_security_headers_hsts_for_forwarded_https_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    set_production_env(monkeypatch)
    app = create_app(get_settings())
    with TestClient(app) as client:
        response = client.get("/", headers={"X-Forwarded-Proto": "https"})

    assert response.headers.get("strict-transport-security") == (
        "max-age=31536000; includeSubDomains"
    )


def test_security_headers_not_added_to_hsts_in_development_https(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = make_app(monkeypatch)
    with TestClient(app, base_url="https://testserver") as client:
        response = client.get("/")

    assert "strict-transport-security" not in response.headers
