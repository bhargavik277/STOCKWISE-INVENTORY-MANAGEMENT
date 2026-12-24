import hashlib
import hmac
import logging
import threading

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.api.v1.endpoints import users as users_endpoint
from app.core import rate_limit as rate_limit_module
from app.core.client_ip import get_client_ip, normalize_ip, parse_trusted_proxy_ips
from app.core.config import Settings, get_settings, validate_settings
from app.core.rate_limit import (
    ADMIN_CREATE_IP_LIMIT,
    ADMIN_CREATE_IP_WINDOW_SECONDS,
    ADMIN_CREATE_USER_LIMIT,
    ADMIN_CREATE_USER_WINDOW_SECONDS,
    LOGIN_EMAIL_LIMIT,
    LOGIN_EMAIL_WINDOW_SECONDS,
    LOGIN_IP_LIMIT,
    LOGIN_IP_WINDOW_SECONDS,
    LOGIN_RESERVATION_LEASE_SECONDS,
    RATE_LIMIT_DETAIL,
    REGISTER_IP_LIMIT,
    REGISTER_IP_WINDOW_SECONDS,
    MemoryRateLimiter,
    RateLimitDecision,
    RateLimiterConfigurationError,
    RedisRateLimiter,
    ResilientRateLimiter,
    admin_create_admin_key,
    admin_create_ip_key,
    build_rate_limiter,
    hash_email,
    login_email_key,
    login_ip_key,
    register_ip_key,
)
from app.main import app
from app.services import auth_service, user_service

TEST_PASSWORD = "Stockwise123"
STRONG_SECRET = "r7Kp2Xm9Qv4Lz8Nw3Tc6Yh1Bs5Jd0Fa2Gu7Ee9Ro4Ui8Pa3Wx6Zc"
STRONG_HMAC_SECRET = "h4Mp8Qw2Er6Ty1Ui9Op3As7Df5Gh0Jk2Lz6Xc8Vb4Nm9Qw2E"
UNIT_HMAC_SECRET = "unit-test-hmac-secret-7d3f9a1c5e2b8d4f6a0c3e7b9d1f5a2c"
LOGIN_URL = "/api/v1/auth/login"
REGISTER_URL = "/api/v1/auth/register"
USERS_URL = "/api/v1/users"


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FailingRedisLimiter:
    def consume(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        raise ConnectionError("redis://user:supersecret@redis.internal:6379/0")

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        raise ConnectionError("redis://user:supersecret@redis.internal:6379/0")

    def reserve(self, key: str, limit: int, window_seconds: int, lease_seconds: int):
        raise ConnectionError("redis://user:supersecret@redis.internal:6379/0")

    def commit_failure(self, key: str, token: str, window_seconds: int) -> None:
        raise ConnectionError("redis://user:supersecret@redis.internal:6379/0")

    def release(self, key: str, token: str, started_at=None) -> None:
        raise ConnectionError("redis://user:supersecret@redis.internal:6379/0")

    def reset(self, key: str) -> None:
        raise ConnectionError("redis://user:supersecret@redis.internal:6379/0")

    def reset_all(self) -> None:
        raise ConnectionError("redis://user:supersecret@redis.internal:6379/0")


class ConfigErrorRedisLimiter(FailingRedisLimiter):
    def _raise(self):
        raise RateLimiterConfigurationError(
            "The redis package is required when REDIS_URL is configured."
        )

    def consume(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        self._raise()

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        self._raise()

    def reserve(self, key: str, limit: int, window_seconds: int, lease_seconds: int):
        self._raise()


class ScriptedFakeRedis:
    """Fake client that returns prepared script results.

    This does NOT execute Redis Lua scripts. It checks only the Python wrapper
    contract and how Python converts script return values into decisions.
    """

    def __init__(self, results: list[list[int]] | None = None) -> None:
        self.results = list(results or [])
        self.calls: list[tuple[str, int, tuple]] = []

    def eval(self, script: str, numkeys: int, *args) -> list[int]:
        self.calls.append((script, numkeys, args))
        if not self.results:
            raise AssertionError("Unexpected eval call in fake Redis client")
        return self.results.pop(0)

    def delete(self, *keys: str) -> int:
        self.calls.append(("delete", 0, keys))
        return len(keys)

    def scan_iter(self, match: str):
        return iter(())


def make_request(
    peer: str | None,
    headers: dict[str, str] | None = None,
) -> Request:
    raw_headers = [
        (key.lower().encode("latin-1"), value.encode("latin-1"))
        for key, value in (headers or {}).items()
    ]
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": raw_headers,
            "client": (peer, 50000) if peer else None,
            "server": ("testserver", 80),
            "scheme": "http",
            "query_string": b"",
            "root_path": "",
        }
    )


def settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "DATABASE_URL": "postgresql+psycopg://stockwise:test@localhost:5432/stockwise_test_db",
        "JWT_SECRET_KEY": STRONG_SECRET,
        "ENVIRONMENT": "development",
        "DEBUG": False,
        "CORS_ORIGINS": "http://localhost:5173",
        "ALLOW_PUBLIC_REGISTRATION": True,
        "REDIS_URL": "",
        "RATE_LIMIT_EMAIL_KEY_SECRET": STRONG_HMAC_SECRET,
    }
    values.update(overrides)
    return Settings(**values)


def register_payload(email: str) -> dict[str, str]:
    return {
        "full_name": "Rate Test",
        "email": email,
        "password": TEST_PASSWORD,
    }


def create_payload(email: str) -> dict[str, str]:
    return {
        "full_name": "Created User",
        "email": email,
        "password": TEST_PASSWORD,
    }


def app_email_key(email: str) -> str:
    return login_email_key(
        email, app.state.settings.rate_limit_email_key_secret
    )


# --- Initial limits and key handling ---


def test_initial_limits_match_approved_policy() -> None:
    assert (LOGIN_IP_LIMIT, LOGIN_IP_WINDOW_SECONDS) == (20, 300)
    assert (LOGIN_EMAIL_LIMIT, LOGIN_EMAIL_WINDOW_SECONDS) == (5, 900)
    assert LOGIN_RESERVATION_LEASE_SECONDS == 60
    assert (REGISTER_IP_LIMIT, REGISTER_IP_WINDOW_SECONDS) == (5, 3600)
    assert (ADMIN_CREATE_USER_LIMIT, ADMIN_CREATE_USER_WINDOW_SECONDS) == (10, 3600)
    assert (ADMIN_CREATE_IP_LIMIT, ADMIN_CREATE_IP_WINDOW_SECONDS) == (20, 3600)


def test_email_keys_use_hmac_and_hide_email_and_secret() -> None:
    expected = hmac.new(
        UNIT_HMAC_SECRET.encode("utf-8"),
        b"user@example.com",
        hashlib.sha256,
    ).hexdigest()
    key = login_email_key("  User@Example.COM ", UNIT_HMAC_SECRET)

    assert key == f"login:email:{expected}"
    assert "user@example.com" not in key.lower()
    assert UNIT_HMAC_SECRET not in key
    assert key == login_email_key("user@example.com", UNIT_HMAC_SECRET)
    assert key != login_email_key("user@example.com", "different-secret-value")
    assert len(hash_email("user@example.com", UNIT_HMAC_SECRET)) == 64
    with pytest.raises(ValueError, match="secret is required"):
        hash_email("user@example.com", "")


# --- In-memory limiter ---


def test_memory_limiter_blocks_over_limit_and_expires() -> None:
    clock = FakeClock()
    limiter = MemoryRateLimiter(clock=clock)

    assert limiter.consume("key", 2, 60).allowed is True
    assert limiter.consume("key", 2, 60).allowed is True
    blocked = limiter.consume("key", 2, 60)
    assert blocked.allowed is False
    assert blocked.retry_after == 60

    clock.advance(59)
    assert limiter.check("key", 2, 60).allowed is False
    clock.advance(1)
    assert limiter.check("key", 2, 60).allowed is True
    assert limiter.consume("key", 2, 60).allowed is True


def test_memory_limiter_check_does_not_consume_and_reset_clears() -> None:
    clock = FakeClock()
    limiter = MemoryRateLimiter(clock=clock)

    assert limiter.consume("key", 1, 60).allowed is True
    assert limiter.check("key", 1, 60).allowed is False
    assert limiter.check("key", 1, 60).allowed is False

    limiter.reset("key")
    assert limiter.check("key", 1, 60).allowed is True
    assert limiter.consume("key", 1, 60).allowed is True

    limiter.reset_all()
    assert limiter.check("key", 1, 60).allowed is True
    assert limiter.key_count == 0


def test_memory_limiter_bounds_key_count_and_purges_expired() -> None:
    clock = FakeClock()
    limiter = MemoryRateLimiter(max_keys=2, clock=clock)

    limiter.consume("first", 5, 60)
    limiter.consume("second", 5, 60)
    assert limiter.key_count == 2

    # Adding a third key evicts the oldest one instead of growing past the cap.
    limiter.consume("third", 5, 60)
    assert limiter.key_count == 2
    again = limiter.consume("first", 1, 60)
    assert again.allowed is True
    assert limiter.key_count == 2

    # Advance past every expiry. A new insert purges expired keys before it
    # needs to evict, so only the fresh key remains.
    clock.advance(61)
    limiter.consume("fresh-one", 5, 60)
    assert limiter.key_count == 1
    assert limiter.consume("fresh-one", 1, 60).allowed is False


def test_memory_limiter_reservation_limit_and_lease_expiry() -> None:
    clock = FakeClock()
    limiter = MemoryRateLimiter(clock=clock)

    first = limiter.reserve("email", 2, 900, 60)
    second = limiter.reserve("email", 2, 900, 60)
    blocked = limiter.reserve("email", 2, 900, 60)
    assert first.allowed is True
    assert second.allowed is True
    assert blocked.allowed is False
    assert 1 <= blocked.retry_after <= 60

    # Abandoned reservations expire after the lease instead of blocking forever.
    clock.advance(61)
    assert limiter.reserve("email", 2, 900, 60).allowed is True


def test_memory_limiter_reservation_count_is_atomic_under_concurrency() -> None:
    limiter = MemoryRateLimiter()
    workers = 20
    barrier = threading.Barrier(workers, timeout=5)
    lock = threading.Lock()
    allowed: list[str] = []
    blocked: list[int] = []

    def worker() -> None:
        barrier.wait()
        result = limiter.reserve("email", 5, 900, 60)
        with lock:
            if result.allowed:
                allowed.append(result.token)
            else:
                blocked.append(result.retry_after)

    threads = [threading.Thread(target=worker) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert all(not thread.is_alive() for thread in threads)
    assert len(allowed) == 5
    assert len(blocked) == workers - 5
    assert all(retry >= 1 for retry in blocked)


def test_reservation_failure_retained_and_release_only_removes_own_slot() -> None:
    clock = FakeClock()
    limiter = MemoryRateLimiter(clock=clock)
    key = "email"
    first = limiter.reserve(key, 2, 900, 60)
    second = limiter.reserve(key, 2, 900, 60)
    assert first.allowed and second.allowed
    assert limiter.reserve(key, 2, 900, 60).allowed is False

    limiter.commit_failure(key, first.token, 900)
    # first failed and keeps its slot; second is still pending.
    assert limiter.reserve(key, 2, 900, 60).allowed is False

    # Releasing the pending second reservation frees exactly one slot; the
    # retained failure still blocks the other slot.
    limiter.release(key, second.token)
    assert limiter.reserve(key, 2, 900, 60).allowed is True
    assert limiter.reserve(key, 2, 900, 60).allowed is False


def test_success_release_clears_older_failures_but_keeps_concurrent_failures() -> None:
    clock = FakeClock()
    limiter = MemoryRateLimiter(clock=clock)
    key = "email"
    limit = 3

    old = limiter.reserve(key, limit, 900, 60)
    assert old.allowed
    limiter.commit_failure(key, old.token, 900)

    # Keep the fake clock at the same tick to prove ordering is by sequence,
    # not by wall-clock timestamp equality.
    success = limiter.reserve(key, limit, 900, 60)
    assert success.allowed
    concurrent = limiter.reserve(key, limit, 900, 60)
    assert concurrent.allowed
    limiter.commit_failure(key, concurrent.token, 900)

    # Successful login clears the failure that happened before its reservation
    # started, but keeps the failure committed by the concurrent request.
    limiter.release(key, success.token, success.started_at)

    assert limiter.reserve(key, limit, 900, 60).allowed is True
    assert limiter.reserve(key, limit, 900, 60).allowed is True
    assert limiter.reserve(key, limit, 900, 60).allowed is False


# --- Fake Redis contract tests (not live Lua execution) ---


def test_fake_redis_counter_ttl_edge_cases_and_retry_after() -> None:
    client = ScriptedFakeRedis(
        [
            [6, 120],  # blocked, positive TTL
            [6, 0],  # blocked, TTL zero (about to expire)
            [6, -1],  # defensive negative TTL
            [5, 120],  # check blocked, positive TTL
            [5, 0],  # check blocked, TTL zero
            [5, -1],  # check blocked, negative TTL
            [0, -2],  # missing key
        ]
    )
    limiter = RedisRateLimiter(client=client, key_prefix="test:rl")

    assert limiter.consume("k", 5, 300) == RateLimitDecision(False, 120)
    assert limiter.consume("k", 5, 300).retry_after == 1
    assert limiter.consume("k", 5, 300).retry_after == 1
    assert limiter.check("k", 5, 300).retry_after == 120
    assert limiter.check("k", 5, 300).retry_after == 1
    assert limiter.check("k", 5, 300).retry_after == 1
    assert limiter.check("k", 5, 300).allowed is True

    for _script, numkeys, args in client.calls:
        assert numkeys == 1
        assert args[0].startswith("test:rl:")
        assert args[1] == 300


def test_fake_redis_ttl_repair_scripts_and_retry_helpers() -> None:
    """Static script contract check; this does not execute Redis Lua."""
    assert "if ttl < 0 then" in rate_limit_module._INCREMENT_SCRIPT
    assert "EXPIRE" in rate_limit_module._INCREMENT_SCRIPT
    assert "if ttl < 0 then" in rate_limit_module._READ_SCRIPT
    assert "EXPIRE" in rate_limit_module._READ_SCRIPT
    assert "PTTL" in rate_limit_module._RESERVE_SCRIPT
    assert "PEXPIRE" in rate_limit_module._RESERVE_SCRIPT
    assert "ZREMRANGEBYSCORE" in rate_limit_module._RELEASE_SCRIPT
    assert rate_limit_module._retry_after_from_ttl(120) == 120
    assert rate_limit_module._retry_after_from_ttl(0) == 1
    assert rate_limit_module._retry_after_from_ttl(-1) == 1
    assert rate_limit_module._retry_after_from_ttl(-2) == 1


def test_fake_redis_reservation_wiring_and_arguments() -> None:
    client = ScriptedFakeRedis(
        [[1, 0, 7], [0, 42], [1], [1], [1]]
    )
    limiter = RedisRateLimiter(client=client, key_prefix="test:rl")

    allowed = limiter.reserve("login:email:abc", 5, 900, 60)
    blocked = limiter.reserve("login:email:abc", 5, 900, 60)
    limiter.commit_failure("login:email:abc", allowed.token, 900)
    limiter.release("login:email:abc", allowed.token, allowed.started_at)
    limiter.release("login:email:abc", allowed.token)

    assert allowed.allowed is True
    assert allowed.token
    assert allowed.started_at == 7.0
    assert blocked.allowed is False
    assert blocked.retry_after == 42

    reserve_call = client.calls[0]
    assert reserve_call[1] == 2
    assert reserve_call[2][0] == "test:rl:login:email:abc:fail"
    assert reserve_call[2][1] == "test:rl:login:email:abc:res"
    assert reserve_call[2][2] == allowed.token
    assert reserve_call[2][3:] == (5, 900000, 60000, "test:rl:seq")

    commit_call = client.calls[2]
    assert commit_call[2][0] == "test:rl:login:email:abc:fail"
    assert commit_call[2][2] == allowed.token
    assert commit_call[2][3:] == (900000, "test:rl:seq")

    release_call = client.calls[3]
    assert release_call[2][2] == allowed.token
    assert release_call[2][3] == 7.0
    release_cancel = client.calls[4]
    assert release_cancel[2][3] == -1


def test_build_rate_limiter_chooses_memory_or_resilient_redis() -> None:
    assert isinstance(build_rate_limiter(redis_url=""), MemoryRateLimiter)
    redis_limiter = build_rate_limiter(redis_url="redis://localhost:6379/0")
    assert isinstance(redis_limiter, ResilientRateLimiter)


def test_build_rate_limiter_fails_when_redis_dependency_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing_import(name: str):
        raise ImportError("No module named redis")

    monkeypatch.setattr(rate_limit_module.importlib, "import_module", missing_import)

    with pytest.raises(
        RateLimiterConfigurationError, match="redis package is required"
    ) as exc:
        build_rate_limiter(redis_url="redis://user:secret-value@localhost:6379/0")

    assert "secret-value" not in str(exc.value)
    assert "redis://" not in str(exc.value)


def test_fallback_logging_is_structured_and_secret_safe(
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock = FakeClock()
    limiter = ResilientRateLimiter(
        FailingRedisLimiter(), MemoryRateLimiter(clock=clock), clock=clock
    )

    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        assert limiter.consume("login:email:hash", 1, 60).allowed is True

    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert getattr(record, "event", None) == "rate_limiter_storage_unavailable"
    assert getattr(record, "fallback", None) == "memory"
    assert getattr(record, "operation", None) == "consume"
    assert getattr(record, "error_type", None) == "ConnectionError"
    assert "supersecret" not in caplog.text
    assert "redis://" not in caplog.text
    assert "login:email" not in caplog.text


def test_resilient_limiter_falls_back_to_bounded_memory_on_transient_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock = FakeClock()
    fallback = MemoryRateLimiter(max_keys=2, clock=clock)
    limiter = ResilientRateLimiter(
        FailingRedisLimiter(), fallback, clock=clock
    )

    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        assert limiter.consume("key", 1, 60).allowed is True
        assert limiter.consume("key", 1, 60).allowed is False
        assert limiter.check("key", 1, 60).allowed is False
        reservation = limiter.reserve("email", 1, 60, 30)
        assert reservation.allowed is True
        limiter.release("email", reservation.token)
        limiter.reset("key")

    assert "rate_limiter_storage_unavailable fallback=memory" in caplog.text
    assert "supersecret" not in caplog.text
    assert "redis://" not in caplog.text

    # The fallback itself enforces the key cap and TTL expiry.
    fallback.consume("k1", 5, 60)
    fallback.consume("k2", 5, 60)
    fallback.consume("k3", 5, 60)
    assert fallback.key_count == 2
    clock.advance(61)
    fallback.consume("k4", 5, 60)
    assert fallback.key_count == 1


def test_resilient_limiter_does_not_hide_configuration_errors(
    caplog: pytest.LogCaptureFixture,
) -> None:
    limiter = ResilientRateLimiter(
        ConfigErrorRedisLimiter(), MemoryRateLimiter()
    )

    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        with pytest.raises(
            RateLimiterConfigurationError, match="redis package is required"
        ):
            limiter.consume("key", 1, 60)
        with pytest.raises(
            RateLimiterConfigurationError, match="redis package is required"
        ):
            limiter.reserve("email", 1, 60, 30)

    assert "rate_limiter_storage_unavailable" not in caplog.text


def test_first_fallback_warning_logs_even_when_clock_is_small(
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock = FakeClock(start=5.0)
    limiter = ResilientRateLimiter(
        FailingRedisLimiter(), MemoryRateLimiter(clock=clock), clock=clock
    )

    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        limiter.consume("key", 1, 60)
        limiter.consume("key", 1, 60)  # throttled
        clock.advance(61)
        limiter.consume("key", 1, 60)

    assert caplog.text.count("rate_limiter_storage_unavailable") == 2


# --- Trusted proxy client IP handling ---


def test_forwarded_headers_are_ignored_without_trusted_proxies() -> None:
    request = make_request(
        "198.51.100.10", {"X-Forwarded-For": "203.0.113.5"}
    )

    assert get_client_ip(request) == "198.51.100.10"
    assert get_client_ip(request, "10.0.0.0/8") == "198.51.100.10"


def test_trusted_proxy_uses_rightmost_untrusted_hop_and_ignores_spoofing() -> None:
    trusted = "10.0.0.0/8"
    request = make_request(
        "10.0.0.1", {"X-Forwarded-For": "1.2.3.4, 203.0.113.5"}
    )

    # The client-controlled leftmost value must not be used.
    assert get_client_ip(request, trusted) == "203.0.113.5"

    multi_hop = make_request(
        "10.0.0.2", {"X-Forwarded-For": "203.0.113.9, 10.0.0.3"}
    )
    assert get_client_ip(multi_hop, trusted) == "203.0.113.9"


def test_trusted_proxy_malformed_header_and_ipv4_mapped_addresses() -> None:
    trusted = "10.0.0.0/8"
    malformed = make_request(
        "10.0.0.1", {"X-Forwarded-For": "not-an-ip"}
    )
    assert get_client_ip(malformed, trusted) == "10.0.0.1"

    mapped = make_request(
        "::ffff:10.0.0.1", {"X-Forwarded-For": "::ffff:203.0.113.7"}
    )
    assert get_client_ip(mapped, trusted) == "203.0.113.7"
    assert normalize_ip("::ffff:203.0.113.7") == "203.0.113.7"


def test_trusted_proxy_parser_rejects_wildcards_and_prefix_zero() -> None:
    for value in ("*", "0.0.0.0/0", "::/0"):
        with pytest.raises(ValueError, match="Wildcard"):
            parse_trusted_proxy_ips(value)
    assert len(parse_trusted_proxy_ips("10.0.0.0/8, 192.168.1.10")) == 2


# --- Configuration rules ---


def test_production_requires_redis_url() -> None:
    prod = settings(
        ENVIRONMENT="production",
        ALLOW_PUBLIC_REGISTRATION=False,
        CORS_ORIGINS="https://stockwise.example.com",
        REDIS_URL="",
    )

    with pytest.raises(RuntimeError, match="REDIS_URL is required in production"):
        validate_settings(prod)


@pytest.mark.parametrize(
    "url",
    [
        "redis://localhost:6379/0",
        "rediss://user:pass@redis.example.com:6380/0",
    ],
)
def test_valid_redis_urls_accepted(url: str) -> None:
    validate_settings(settings(REDIS_URL=url))


@pytest.mark.parametrize(
    "url",
    [
        "redis://",
        "http://localhost:6379/0",
        "redis://:secret-value@/0",
        "redis://localhost:notaport/0",
    ],
)
def test_invalid_redis_urls_rejected_without_echoing_value(url: str) -> None:
    with pytest.raises(RuntimeError, match="REDIS_URL") as exc:
        validate_settings(settings(REDIS_URL=url))

    assert "secret-value" not in str(exc.value)
    assert "notaport" not in str(exc.value)
    assert "http://" not in url or "http://" not in str(exc.value)


def test_production_requires_hmac_secret() -> None:
    prod = settings(
        ENVIRONMENT="production",
        ALLOW_PUBLIC_REGISTRATION=False,
        REDIS_URL="redis://localhost:6379/0",
        RATE_LIMIT_EMAIL_KEY_SECRET="",
    )

    with pytest.raises(
        RuntimeError, match="RATE_LIMIT_EMAIL_KEY_SECRET is required in production"
    ):
        validate_settings(prod)


def test_trusted_proxy_settings_reject_wildcards_and_prefix_zero() -> None:
    for value in ("*", "0.0.0.0/0", "::/0"):
        with pytest.raises(RuntimeError, match="wildcard|prefix length zero"):
            validate_settings(settings(TRUSTED_PROXY_IPS=value))

    with pytest.raises(RuntimeError, match="invalid IP address or network"):
        validate_settings(settings(TRUSTED_PROXY_IPS="not-a-cidr"))

    valid = settings(TRUSTED_PROXY_IPS="10.0.0.0/8, 192.168.1.10, 2001:db8::/32")
    validate_settings(valid)
    assert valid.trusted_proxy_ips == [
        "10.0.0.0/8",
        "192.168.1.10",
        "2001:db8::/32",
    ]


# --- Login rate limits ---


def test_login_per_ip_limit_blocks_before_authentication(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls: list[str] = []

    def reject_login(db: Session, email: str, password: str):
        calls.append(email)
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    monkeypatch.setattr(auth_service, "authenticate_user", reject_login)

    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        for index in range(LOGIN_IP_LIMIT):
            response = client.post(
                LOGIN_URL,
                json={
                    "email": f"user{index}@example.com",
                    "password": TEST_PASSWORD,
                },
            )
            assert response.status_code == 401

        blocked = client.post(
            LOGIN_URL,
            json={"email": "blocked@example.com", "password": TEST_PASSWORD},
        )

    assert blocked.status_code == 429
    assert blocked.json()["detail"] == RATE_LIMIT_DETAIL
    assert int(blocked.headers["Retry-After"]) >= 1
    assert blocked.headers["Cache-Control"] == "no-store"
    assert len(calls) == LOGIN_IP_LIMIT
    assert "rate_limit_blocked scope=login_ip" in caplog.text
    assert "blocked@example.com" not in caplog.text
    assert TEST_PASSWORD not in caplog.text
    assert app.state.settings.rate_limit_email_key_secret not in caplog.text


def test_login_per_email_limit_is_generic_and_blocks_before_auth(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[str] = []

    def reject_login(db: Session, email: str, password: str):
        calls.append(email)
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    monkeypatch.setattr(auth_service, "authenticate_user", reject_login)

    for _ in range(LOGIN_EMAIL_LIMIT):
        response = client.post(
            LOGIN_URL,
            json={"email": "Victim@Example.com", "password": "WrongPass123"},
        )
        assert response.status_code == 401
        assert response.json()["detail"] == "Incorrect email or password."

    blocked = client.post(
        LOGIN_URL,
        json={"email": "victim@example.com", "password": TEST_PASSWORD},
    )

    assert blocked.status_code == 429
    assert blocked.json()["detail"] == RATE_LIMIT_DETAIL
    assert int(blocked.headers["Retry-After"]) >= 1
    assert len(calls) == LOGIN_EMAIL_LIMIT

    # The email-blocked request above must not consume the shared IP quota.
    limiter = app.state.rate_limiter
    assert limiter.check(
        login_ip_key("testclient"),
        LOGIN_EMAIL_LIMIT + 1,
        LOGIN_IP_WINDOW_SECONDS,
    ).allowed is True

    # A different email is not blocked by the victim's per-email limit.
    other = client.post(
        LOGIN_URL,
        json={"email": "other@example.com", "password": TEST_PASSWORD},
    )
    assert other.status_code == 401
    assert len(calls) == LOGIN_EMAIL_LIMIT + 1


def test_login_checks_email_limit_before_verify_password(
    client: TestClient,
    admin_user,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    limiter = app.state.rate_limiter
    key = app_email_key(admin_user.email)
    for _ in range(LOGIN_EMAIL_LIMIT):
        reservation = limiter.reserve(
            key,
            LOGIN_EMAIL_LIMIT,
            LOGIN_EMAIL_WINDOW_SECONDS,
            LOGIN_RESERVATION_LEASE_SECONDS,
        )
        assert reservation.allowed
        limiter.commit_failure(
            key, reservation.token, LOGIN_EMAIL_WINDOW_SECONDS
        )

    verify_calls: list[str] = []

    def spy_verify(password: str, hashed: str) -> bool:
        verify_calls.append(password)
        return True

    monkeypatch.setattr(auth_service, "verify_password", spy_verify)
    response = client.post(
        LOGIN_URL,
        json={"email": admin_user.email, "password": TEST_PASSWORD},
    )

    assert response.status_code == 429
    assert verify_calls == []


def test_login_success_releases_own_reservation_and_clears_older_failures(
    client: TestClient, admin_user
) -> None:
    limiter = app.state.rate_limiter
    key = app_email_key(admin_user.email)
    for _ in range(2):
        reservation = limiter.reserve(
            key,
            LOGIN_EMAIL_LIMIT,
            LOGIN_EMAIL_WINDOW_SECONDS,
            LOGIN_RESERVATION_LEASE_SECONDS,
        )
        assert reservation.allowed
        limiter.commit_failure(
            key, reservation.token, LOGIN_EMAIL_WINDOW_SECONDS
        )

    response = client.post(
        LOGIN_URL,
        json={"email": admin_user.email, "password": TEST_PASSWORD},
    )

    assert response.status_code == 200
    # With limit 1, a successful login must have cleared the two older
    # failures and released its own reservation.
    assert limiter.reserve(
        key, 1, LOGIN_EMAIL_WINDOW_SECONDS, LOGIN_RESERVATION_LEASE_SECONDS
    ).allowed is True


def test_login_unexpected_error_releases_reservation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = {"count": 0}

    def auth_with_error(db: Session, email: str, password: str):
        calls["count"] += 1
        if calls["count"] == 1:
            raise HTTPException(status_code=500, detail="Unexpected failure.")
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    monkeypatch.setattr(auth_service, "authenticate_user", auth_with_error)

    failed = client.post(
        LOGIN_URL,
        json={"email": "error@example.com", "password": TEST_PASSWORD},
    )
    assert failed.status_code == 500

    for _ in range(LOGIN_EMAIL_LIMIT):
        response = client.post(
            LOGIN_URL,
            json={"email": "error@example.com", "password": "WrongPass123"},
        )
        assert response.status_code == 401

    blocked = client.post(
        LOGIN_URL,
        json={"email": "error@example.com", "password": TEST_PASSWORD},
    )
    assert blocked.status_code == 429


def test_concurrent_login_requests_never_exceed_email_limit(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    total_requests = LOGIN_EMAIL_LIMIT * 2
    start_barrier = threading.Barrier(total_requests, timeout=10)
    release_event = threading.Event()
    blocked_enough = threading.Event()
    results: list[int] = []
    reached = 0
    blocked = 0
    lock = threading.Lock()

    def fake_auth(db: Session, email: str, password: str):
        nonlocal reached
        with lock:
            reached += 1
        # Hold all allowed requests inside authentication until the test
        # confirms the other requests were blocked before reaching this point.
        release_event.wait(timeout=10)
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    monkeypatch.setattr(auth_service, "authenticate_user", fake_auth)

    def worker() -> None:
        nonlocal blocked
        start_barrier.wait()
        response = client.post(
            LOGIN_URL,
            json={"email": "race@example.com", "password": TEST_PASSWORD},
        )
        with lock:
            results.append(response.status_code)
            if response.status_code == 429:
                blocked += 1
                if blocked == total_requests - LOGIN_EMAIL_LIMIT:
                    blocked_enough.set()

    threads = [threading.Thread(target=worker) for _ in range(total_requests)]
    for thread in threads:
        thread.start()

    blocked_ready = blocked_enough.wait(timeout=10)
    release_event.set()
    for thread in threads:
        thread.join(timeout=10)

    assert blocked_ready, "Expected blocked requests to return 429 while slots were held"
    assert all(not thread.is_alive() for thread in threads)
    assert reached == LOGIN_EMAIL_LIMIT
    assert results.count(401) == LOGIN_EMAIL_LIMIT
    assert results.count(429) == total_requests - LOGIN_EMAIL_LIMIT


# --- Registration rate limits ---


def test_development_registration_is_limited_per_ip(
    client: TestClient,
    admin_user,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls: list[str] = []

    def fake_register(db: Session, payload):
        calls.append(str(payload.email))
        return admin_user

    monkeypatch.setattr(auth_service, "register_user", fake_register)

    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        for index in range(REGISTER_IP_LIMIT):
            response = client.post(
                REGISTER_URL, json=register_payload(f"new{index}@example.com")
            )
            assert response.status_code == 201

        blocked = client.post(
            REGISTER_URL, json=register_payload("blocked@example.com")
        )

    assert blocked.status_code == 429
    assert blocked.json()["detail"] == RATE_LIMIT_DETAIL
    assert int(blocked.headers["Retry-After"]) >= 1
    assert len(calls) == REGISTER_IP_LIMIT
    assert "rate_limit_blocked scope=register_ip" in caplog.text
    assert "blocked@example.com" not in caplog.text


def test_production_registration_returns_403_and_never_consumes_limiter(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DEBUG", "false")
    monkeypatch.setenv("CORS_ORIGINS", "https://stockwise.example.com")
    monkeypatch.setenv("ALLOW_PUBLIC_REGISTRATION", "false")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    get_settings.cache_clear()

    for index in range(REGISTER_IP_LIMIT + 1):
        response = client.post(
            REGISTER_URL, json=register_payload(f"prod{index}@example.com")
        )
        assert response.status_code == 403
        assert response.json()["detail"] == "Public registration is disabled."

    limiter = app.state.rate_limiter
    assert limiter.check(register_ip_key("testclient"), 1, REGISTER_IP_WINDOW_SECONDS).allowed


# --- Admin user creation limits ---


def test_admin_user_creation_is_limited_per_admin(
    client: TestClient,
    admin_user,
    admin_headers: dict[str, str],
    staff_user,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    calls: list[str] = []

    def fake_create_user(db: Session, payload):
        calls.append(str(payload.email))
        return staff_user

    monkeypatch.setattr(user_service, "create_user", fake_create_user)

    with caplog.at_level(logging.WARNING, logger="app.core.rate_limit"):
        for index in range(ADMIN_CREATE_USER_LIMIT):
            response = client.post(
                USERS_URL,
                json=create_payload(f"staff{index}@example.com"),
                headers=admin_headers,
            )
            assert response.status_code == 201

        blocked = client.post(
            USERS_URL,
            json=create_payload("blocked-staff@example.com"),
            headers=admin_headers,
        )

    assert blocked.status_code == 429
    assert blocked.json()["detail"] == RATE_LIMIT_DETAIL
    assert int(blocked.headers["Retry-After"]) >= 1
    assert len(calls) == ADMIN_CREATE_USER_LIMIT
    assert admin_create_admin_key(admin_user.id) == (
        f"admin_create:admin:{admin_user.id}"
    )
    assert "rate_limit_blocked scope=admin_create_admin" in caplog.text
    assert admin_headers["Authorization"] not in caplog.text

    # The already-blocked admin request above must not consume the shared IP
    # quota: the IP count should still be 10, not 11.
    limiter = app.state.rate_limiter
    assert limiter.check(
        admin_create_ip_key("testclient"),
        ADMIN_CREATE_USER_LIMIT + 1,
        ADMIN_CREATE_IP_WINDOW_SECONDS,
    ).allowed is True


def test_admin_user_creation_is_limited_per_ip(
    client: TestClient,
    admin_headers: dict[str, str],
    staff_user,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(users_endpoint, "ADMIN_CREATE_USER_LIMIT", 100)
    calls: list[str] = []

    def fake_create_user(db: Session, payload):
        calls.append(str(payload.email))
        return staff_user

    monkeypatch.setattr(user_service, "create_user", fake_create_user)

    for index in range(ADMIN_CREATE_IP_LIMIT):
        response = client.post(
            USERS_URL,
            json=create_payload(f"ip-staff{index}@example.com"),
            headers=admin_headers,
        )
        assert response.status_code == 201

    blocked = client.post(
        USERS_URL,
        json=create_payload("ip-blocked@example.com"),
        headers=admin_headers,
    )

    assert blocked.status_code == 429
    assert blocked.json()["detail"] == RATE_LIMIT_DETAIL
    assert int(blocked.headers["Retry-After"]) >= 1
    assert len(calls) == ADMIN_CREATE_IP_LIMIT
    assert admin_create_ip_key("testclient") == "admin_create:ip:testclient"
    assert login_ip_key("testclient") == "login:ip:testclient"
