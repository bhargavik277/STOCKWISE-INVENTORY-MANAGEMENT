"""Rate limiting for authentication and admin user creation.

Redis is the production backend. A bounded in-memory backend is used for local
development, isolated tests, and as a fail-open emergency fallback when Redis is
temporarily unavailable.

Important fallback limitation: emergency in-memory counters are per process.
They are not shared with other workers and are lost when Redis recovers.
"""

from __future__ import annotations

import hashlib
import hmac
import importlib
import logging
import math
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

logger = logging.getLogger(__name__)

# Initial limits approved for Stage 14C.
LOGIN_IP_LIMIT = 20
LOGIN_IP_WINDOW_SECONDS = 300
LOGIN_EMAIL_LIMIT = 5
LOGIN_EMAIL_WINDOW_SECONDS = 900
LOGIN_RESERVATION_LEASE_SECONDS = 60
REGISTER_IP_LIMIT = 5
REGISTER_IP_WINDOW_SECONDS = 3600
ADMIN_CREATE_USER_LIMIT = 10
ADMIN_CREATE_USER_WINDOW_SECONDS = 3600
ADMIN_CREATE_IP_LIMIT = 20
ADMIN_CREATE_IP_WINDOW_SECONDS = 3600

RATE_LIMIT_DETAIL = "Too many attempts. Please wait and try again."
MEMORY_MAX_KEYS = 10_000
REDIS_KEY_PREFIX = "stockwise:rl"
_FALLBACK_ERROR_LOG_INTERVAL_SECONDS = 60.0


class RateLimiterConfigurationError(RuntimeError):
    """Permanent Redis dependency or configuration error.

    This must never silently fall back to memory-only protection.
    """


@dataclass(frozen=True)
class RateLimitDecision:
    """Result of one counter rate-limit check."""

    allowed: bool
    retry_after: int = 0


@dataclass(frozen=True)
class Reservation:
    """Result of an atomic login-email reservation attempt."""

    allowed: bool
    token: str = ""
    started_at: float = 0.0
    retry_after: int = 0


class RateLimitExceeded(Exception):
    """Raised when a caller must be rejected with HTTP 429."""

    def __init__(self, retry_after: int) -> None:
        self.retry_after = max(1, int(retry_after))
        super().__init__(RATE_LIMIT_DETAIL)


class RateLimiter(Protocol):
    """Common interface for rate-limit storage backends."""

    def consume(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        """Record one attempt and return whether it is allowed."""

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        """Check a key without recording an attempt."""

    def reserve(
        self, key: str, limit: int, window_seconds: int, lease_seconds: int
    ) -> Reservation:
        """Atomically reserve one attempt slot before password verification."""

    def commit_failure(self, key: str, token: str, window_seconds: int) -> None:
        """Keep a reserved attempt as a failure."""

    def release(
        self, key: str, token: str, started_at: float | None = None
    ) -> None:
        """Release one reservation without touching other reservations.

        When ``started_at`` is provided (successful login), failures committed
        before this reservation started are cleared. Failures committed by
        concurrent requests after this reservation started are kept.
        """

    def reset(self, key: str) -> None:
        """Clear all state for one key."""

    def reset_all(self) -> None:
        """Clear all limiter state. Intended for tests only."""


@dataclass
class _MemoryRecord:
    counter: int = 0
    counter_expires_at: float = 0.0
    # Each failure is (order_sequence, expires_at).
    failures: list[tuple[int, float]] = field(default_factory=list)
    # Each reservation is token -> (lease_expires_at, start_sequence).
    reservations: dict[str, tuple[float, int]] = field(default_factory=dict)


class MemoryRateLimiter:
    """Thread-safe in-memory limiter with TTL expiry and a key-count bound."""

    def __init__(
        self,
        max_keys: int = MEMORY_MAX_KEYS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_keys = max(1, int(max_keys))
        self._clock = clock
        self._records: dict[str, _MemoryRecord] = {}
        self._sequence = 0
        self._lock = threading.Lock()

    @property
    def key_count(self) -> int:
        with self._lock:
            return len(self._records)

    def _prune_record_locked(self, record: _MemoryRecord, now: float) -> None:
        if record.counter_expires_at <= now:
            record.counter = 0
            record.counter_expires_at = 0.0
        record.failures = [
            (order_sequence, expires_at)
            for order_sequence, expires_at in record.failures
            if expires_at > now
        ]
        record.reservations = {
            token: (lease_expires_at, start_sequence)
            for token, (lease_expires_at, start_sequence) in record.reservations.items()
            if lease_expires_at > now
        }

    def _record_is_empty(self, record: _MemoryRecord) -> bool:
        return (
            record.counter <= 0
            and not record.failures
            and not record.reservations
        )

    def _record_next_expiry(self, record: _MemoryRecord) -> float:
        expiries: list[float] = []
        if record.counter > 0 and record.counter_expires_at > 0:
            expiries.append(record.counter_expires_at)
        expiries.extend(expires_at for _, expires_at in record.failures)
        expiries.extend(
            lease_expires_at
            for lease_expires_at, _ in record.reservations.values()
        )
        return min(expiries) if expiries else 0.0

    def _purge_expired_locked(self, now: float) -> None:
        for key in list(self._records):
            record = self._records[key]
            self._prune_record_locked(record, now)
            if self._record_is_empty(record):
                del self._records[key]

    def _evict_until_room_locked(self, now: float) -> None:
        self._purge_expired_locked(now)
        while len(self._records) >= self._max_keys:
            oldest_key = min(
                self._records,
                key=lambda key: self._record_next_expiry(self._records[key]),
            )
            del self._records[oldest_key]

    def consume(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        window = max(1, int(window_seconds))
        now = self._clock()
        with self._lock:
            record = self._records.get(key)
            if record is None:
                self._evict_until_room_locked(now)
                record = _MemoryRecord()
                self._records[key] = record
            else:
                self._prune_record_locked(record, now)

            if record.counter <= 0:
                record.counter = 1
                record.counter_expires_at = now + window
            else:
                record.counter += 1

            if record.counter > limit:
                return RateLimitDecision(
                    allowed=False,
                    retry_after=max(
                        1, math.ceil(record.counter_expires_at - now)
                    ),
                )
            return RateLimitDecision(allowed=True)

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        now = self._clock()
        with self._lock:
            record = self._records.get(key)
            if record is None:
                return RateLimitDecision(allowed=True)
            self._prune_record_locked(record, now)
            if record.counter >= limit and record.counter > 0:
                return RateLimitDecision(
                    allowed=False,
                    retry_after=max(
                        1, math.ceil(record.counter_expires_at - now)
                    ),
                )
            return RateLimitDecision(allowed=True)

    def reserve(
        self, key: str, limit: int, window_seconds: int, lease_seconds: int
    ) -> Reservation:
        window = max(1, int(window_seconds))
        lease = max(1, int(lease_seconds))
        now = self._clock()
        with self._lock:
            record = self._records.get(key)
            if record is None:
                self._evict_until_room_locked(now)
                record = _MemoryRecord()
                self._records[key] = record
            else:
                self._prune_record_locked(record, now)

            active_total = len(record.failures) + len(record.reservations)
            if active_total >= limit:
                expiries = [
                    expires_at for _, expires_at in record.failures
                ] + [
                    lease_expires_at
                    for lease_expires_at, _ in record.reservations.values()
                ]
                retry_after = (
                    max(1, math.ceil(min(expiries) - now))
                    if expiries
                    else max(1, window)
                )
                return Reservation(allowed=False, retry_after=retry_after)

            token = secrets.token_hex(16)
            self._sequence += 1
            start_sequence = self._sequence
            record.reservations[token] = (now + lease, start_sequence)
            return Reservation(
                allowed=True, token=token, started_at=float(start_sequence)
            )

    def commit_failure(self, key: str, token: str, window_seconds: int) -> None:
        window = max(1, int(window_seconds))
        now = self._clock()
        with self._lock:
            record = self._records.get(key)
            if record is None:
                self._evict_until_room_locked(now)
                record = _MemoryRecord()
                self._records[key] = record
            else:
                self._prune_record_locked(record, now)

            record.reservations.pop(token, None)
            self._sequence += 1
            record.failures.append((self._sequence, now + window))

    def release(
        self, key: str, token: str, started_at: float | None = None
    ) -> None:
        now = self._clock()
        with self._lock:
            record = self._records.get(key)
            if record is None:
                return
            self._prune_record_locked(record, now)
            record.reservations.pop(token, None)
            if started_at is not None:
                # Keep failures committed after this reservation started by a
                # concurrent request; clear only older failures.
                record.failures = [
                    (order_sequence, expires_at)
                    for order_sequence, expires_at in record.failures
                    if order_sequence > started_at
                ]
            if self._record_is_empty(record):
                del self._records[key]

    def reset(self, key: str) -> None:
        with self._lock:
            self._records.pop(key, None)

    def reset_all(self) -> None:
        with self._lock:
            self._records.clear()


# Lua scripts use Redis server time for consistent expiry decisions.
_INCREMENT_SCRIPT = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
local ttl = redis.call('TTL', KEYS[1])
if ttl < 0 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
  ttl = tonumber(ARGV[1])
end
return {current, ttl}
"""

_READ_SCRIPT = """
local value = redis.call('GET', KEYS[1])
if not value then
  return {0, 0}
end
local ttl = redis.call('TTL', KEYS[1])
if ttl < 0 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
  ttl = tonumber(ARGV[1])
end
return {tonumber(value) or 0, ttl}
"""

_RESERVE_SCRIPT = """
local time_parts = redis.call('TIME')
local now = tonumber(time_parts[1]) * 1000 + math.floor(tonumber(time_parts[2]) / 1000)
local limit = tonumber(ARGV[2])
local window_ms = tonumber(ARGV[3])
local lease_ms = tonumber(ARGV[4])

redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window_ms)
redis.call('ZREMRANGEBYSCORE', KEYS[2], '-inf', now)

local failures = redis.call('ZCARD', KEYS[1])
local active = redis.call('ZCARD', KEYS[2])
if (failures + active) >= limit then
  local retry_ms = nil
  local oldest_failure = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
  if #oldest_failure >= 2 then
    local remaining = tonumber(oldest_failure[2]) + window_ms - now
    if remaining > 0 then retry_ms = remaining end
  end
  local oldest_reservation = redis.call('ZRANGE', KEYS[2], 0, 0, 'WITHSCORES')
  if #oldest_reservation >= 2 then
    local remaining = tonumber(oldest_reservation[2]) - now
    if remaining > 0 and (retry_ms == nil or remaining < retry_ms) then
      retry_ms = remaining
    end
  end
  if retry_ms == nil then retry_ms = window_ms end
  if failures > 0 and redis.call('PTTL', KEYS[1]) < 0 then
    redis.call('PEXPIRE', KEYS[1], window_ms)
  end
  if active > 0 and redis.call('PTTL', KEYS[2]) < 0 then
    redis.call('PEXPIRE', KEYS[2], lease_ms)
  end
  local retry_seconds = math.ceil(retry_ms / 1000)
  if retry_seconds < 1 then retry_seconds = 1 end
  return {0, retry_seconds}
end

local sequence = redis.call('INCR', ARGV[5])
redis.call('ZADD', KEYS[2], now + lease_ms, ARGV[1])
redis.call('PEXPIRE', KEYS[2], lease_ms)
if failures > 0 and redis.call('PTTL', KEYS[1]) < 0 then
  redis.call('PEXPIRE', KEYS[1], window_ms)
end
return {1, 0, sequence}
"""

_COMMIT_FAILURE_SCRIPT = """
local time_parts = redis.call('TIME')
local now = tonumber(time_parts[1]) * 1000 + math.floor(tonumber(time_parts[2]) / 1000)
local window_ms = tonumber(ARGV[2])
local sequence = redis.call('INCR', ARGV[3])
local member = tostring(sequence) .. ':' .. ARGV[1]

redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window_ms)
redis.call('ZREMRANGEBYSCORE', KEYS[2], '-inf', now)
redis.call('ZREM', KEYS[2], ARGV[1])
redis.call('ZADD', KEYS[1], now, member)
redis.call('PEXPIRE', KEYS[1], window_ms)
if redis.call('ZCARD', KEYS[2]) == 0 then
  redis.call('DEL', KEYS[2])
end
return 1
"""

_RELEASE_SCRIPT = """
local time_parts = redis.call('TIME')
local now = tonumber(time_parts[1]) * 1000 + math.floor(tonumber(time_parts[2]) / 1000)

redis.call('ZREMRANGEBYSCORE', KEYS[2], '-inf', now)
redis.call('ZREM', KEYS[2], ARGV[1])
local started_at = tonumber(ARGV[2])
if started_at ~= nil and started_at >= 0 then
  local failures = redis.call('ZRANGE', KEYS[1], 0, -1)
  for _, member in ipairs(failures) do
    local separator = string.find(member, ':', 1, true)
    if separator ~= nil then
      local failure_sequence = tonumber(string.sub(member, 1, separator - 1))
      if failure_sequence ~= nil and failure_sequence <= started_at then
        redis.call('ZREM', KEYS[1], member)
      end
    end
  end
end
if redis.call('ZCARD', KEYS[2]) == 0 then
  redis.call('DEL', KEYS[2])
end
return 1
"""


def _load_redis_module() -> Any:
    try:
        return importlib.import_module("redis")
    except ImportError:
        raise RateLimiterConfigurationError(
            "The redis package is required when REDIS_URL is configured."
        ) from None


def _retry_after_from_ttl(ttl: int) -> int:
    # TTL 0 means the key expires within one second. Use 1, never the window.
    # Negative values are repaired by the Lua scripts; this is a safe minimum.
    return max(1, int(ttl))


class RedisRateLimiter:
    """Redis-backed limiter using atomic Lua scripts and key TTL expiry."""

    def __init__(
        self,
        client: Any | None = None,
        *,
        url: str = "",
        timeout_seconds: float = 0.5,
        key_prefix: str = REDIS_KEY_PREFIX,
    ) -> None:
        self._client = client
        self._url = url
        self._timeout_seconds = timeout_seconds
        self._key_prefix = key_prefix
        self._client_lock = threading.Lock()

    def _get_client(self) -> Any:
        if self._client is None:
            with self._client_lock:
                if self._client is None:
                    redis_module = _load_redis_module()
                    try:
                        self._client = redis_module.Redis.from_url(
                            self._url,
                            socket_connect_timeout=self._timeout_seconds,
                            socket_timeout=self._timeout_seconds,
                            decode_responses=True,
                        )
                    except (TypeError, ValueError):
                        raise RateLimiterConfigurationError(
                            "REDIS_URL is not valid."
                        ) from None
        return self._client

    def _full_key(self, key: str) -> str:
        return f"{self._key_prefix}:{key}"

    def _failure_key(self, key: str) -> str:
        return f"{self._key_prefix}:{key}:fail"

    def _reservation_key(self, key: str) -> str:
        return f"{self._key_prefix}:{key}:res"

    def _sequence_key(self) -> str:
        return f"{self._key_prefix}:seq"

    def consume(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        window = max(1, int(window_seconds))
        result = self._get_client().eval(
            _INCREMENT_SCRIPT, 1, self._full_key(key), window
        )
        count = int(result[0])
        ttl = int(result[1])
        if count > limit:
            return RateLimitDecision(
                allowed=False,
                retry_after=_retry_after_from_ttl(ttl),
            )
        return RateLimitDecision(allowed=True)

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        window = max(1, int(window_seconds))
        result = self._get_client().eval(
            _READ_SCRIPT, 1, self._full_key(key), window
        )
        count = int(result[0])
        ttl = int(result[1])
        if count >= limit:
            return RateLimitDecision(
                allowed=False,
                retry_after=_retry_after_from_ttl(ttl),
            )
        return RateLimitDecision(allowed=True)

    def reserve(
        self, key: str, limit: int, window_seconds: int, lease_seconds: int
    ) -> Reservation:
        window_ms = max(1, int(window_seconds)) * 1000
        lease_ms = max(1, int(lease_seconds)) * 1000
        token = secrets.token_hex(16)
        result = self._get_client().eval(
            _RESERVE_SCRIPT,
            2,
            self._failure_key(key),
            self._reservation_key(key),
            token,
            limit,
            window_ms,
            lease_ms,
            self._sequence_key(),
        )
        if int(result[0]) == 1:
            return Reservation(
                allowed=True,
                token=token,
                started_at=float(result[2]),
            )
        return Reservation(
            allowed=False,
            retry_after=max(1, int(result[1])),
        )

    def commit_failure(self, key: str, token: str, window_seconds: int) -> None:
        window_ms = max(1, int(window_seconds)) * 1000
        self._get_client().eval(
            _COMMIT_FAILURE_SCRIPT,
            2,
            self._failure_key(key),
            self._reservation_key(key),
            token,
            window_ms,
            self._sequence_key(),
        )

    def release(
        self, key: str, token: str, started_at: float | None = None
    ) -> None:
        started_value = -1 if started_at is None else started_at
        self._get_client().eval(
            _RELEASE_SCRIPT,
            2,
            self._failure_key(key),
            self._reservation_key(key),
            token,
            started_value,
        )

    def reset(self, key: str) -> None:
        client = self._get_client()
        client.delete(
            self._full_key(key),
            self._failure_key(key),
            self._reservation_key(key),
        )

    def reset_all(self) -> None:
        client = self._get_client()
        keys = list(client.scan_iter(match=f"{self._key_prefix}:*"))
        if keys:
            client.delete(*keys)


class ResilientRateLimiter:
    """Use Redis when available; otherwise use the bounded memory fallback.

    Transient Redis errors use the per-process fallback (fail-open). Permanent
    dependency/configuration errors are raised, never hidden by fallback.
    """

    def __init__(
        self,
        primary: RateLimiter,
        fallback: RateLimiter | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._primary = primary
        self._fallback = fallback if fallback is not None else MemoryRateLimiter()
        self._clock = clock
        self._last_error_log: float | None = None
        self._log_lock = threading.Lock()

    def _log_unavailable(
        self,
        operation: str = "unknown",
        error_type: str = "unknown",
    ) -> None:
        now = self._clock()
        with self._log_lock:
            if (
                self._last_error_log is not None
                and now - self._last_error_log
                < _FALLBACK_ERROR_LOG_INTERVAL_SECONDS
            ):
                return
            self._last_error_log = now
        # Fixed fields only: never log Redis URLs, credentials, tokens or
        # user data. The exception message is intentionally not logged.
        logger.warning(
            "rate_limiter_storage_unavailable fallback=memory operation=%s "
            "error_type=%s",
            operation,
            error_type,
            extra={
                "event": "rate_limiter_storage_unavailable",
                "fallback": "memory",
                "operation": operation,
                "error_type": error_type,
            },
        )

    def _call_primary(self, method_name: str, *args: Any) -> Any:
        try:
            return getattr(self._primary, method_name)(*args)
        except RateLimiterConfigurationError:
            raise
        except Exception as exc:
            self._log_unavailable(method_name, type(exc).__name__)
            return getattr(self._fallback, method_name)(*args)

    def consume(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        return self._call_primary("consume", key, limit, window_seconds)

    def check(self, key: str, limit: int, window_seconds: int) -> RateLimitDecision:
        return self._call_primary("check", key, limit, window_seconds)

    def reserve(
        self, key: str, limit: int, window_seconds: int, lease_seconds: int
    ) -> Reservation:
        return self._call_primary(
            "reserve", key, limit, window_seconds, lease_seconds
        )

    def commit_failure(self, key: str, token: str, window_seconds: int) -> None:
        self._call_primary("commit_failure", key, token, window_seconds)

    def release(
        self, key: str, token: str, started_at: float | None = None
    ) -> None:
        self._call_primary("release", key, token, started_at)

    def reset(self, key: str) -> None:
        try:
            self._primary.reset(key)
        except RateLimiterConfigurationError:
            raise
        except Exception as exc:
            self._log_unavailable("reset", type(exc).__name__)
        self._fallback.reset(key)

    def reset_all(self) -> None:
        try:
            self._primary.reset_all()
        except RateLimiterConfigurationError:
            raise
        except Exception as exc:
            self._log_unavailable("reset_all", type(exc).__name__)
        self._fallback.reset_all()


def build_rate_limiter(
    *, redis_url: str = "", redis_timeout_seconds: float = 0.5
) -> RateLimiter:
    """Build the production Redis limiter or the local in-memory limiter."""
    url = redis_url.strip()
    if not url:
        return MemoryRateLimiter()
    # Verify the client dependency at startup, without connecting to Redis.
    _load_redis_module()
    primary = RedisRateLimiter(url=url, timeout_seconds=redis_timeout_seconds)
    return ResilientRateLimiter(primary, MemoryRateLimiter())


def normalize_email_for_key(email: str) -> str:
    """Normalize an email before hashing it for a rate-limit key."""
    return email.strip().lower()


def hash_email(email: str, secret: str) -> str:
    """Return keyed HMAC-SHA256 so raw emails and the key never appear in logs."""
    if not secret:
        raise ValueError("An email key secret is required.")
    normalized = normalize_email_for_key(email)
    return hmac.new(
        secret.encode("utf-8"),
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def login_email_key(email: str, secret: str) -> str:
    return f"login:email:{hash_email(email, secret)}"


def login_ip_key(client_ip: str) -> str:
    return f"login:ip:{client_ip}"


def register_ip_key(client_ip: str) -> str:
    return f"register:ip:{client_ip}"


def admin_create_admin_key(admin_id: int) -> str:
    return f"admin_create:admin:{int(admin_id)}"


def admin_create_ip_key(client_ip: str) -> str:
    return f"admin_create:ip:{client_ip}"


def _key_fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def _raise_blocked(scope: str, key: str, retry_after: int) -> None:
    logger.warning(
        "rate_limit_blocked scope=%s key_hash=%s retry_after=%s",
        scope,
        _key_fingerprint(key),
        retry_after,
    )
    raise RateLimitExceeded(retry_after)


def _raise_if_blocked(
    scope: str, key: str, decision: RateLimitDecision | Reservation
) -> None:
    if decision.allowed:
        return
    _raise_blocked(scope, key, decision.retry_after)


def consume_or_raise(
    limiter: RateLimiter,
    key: str,
    limit: int,
    window_seconds: int,
    scope: str,
) -> None:
    """Consume one attempt and raise RateLimitExceeded when over the limit."""
    decision = limiter.consume(key, limit, window_seconds)
    _raise_if_blocked(scope, key, decision)


def check_or_raise(
    limiter: RateLimiter,
    key: str,
    limit: int,
    window_seconds: int,
    scope: str,
) -> None:
    """Check a key without consuming and raise when it is already blocked."""
    decision = limiter.check(key, limit, window_seconds)
    _raise_if_blocked(scope, key, decision)


def reserve_or_raise(
    limiter: RateLimiter,
    key: str,
    limit: int,
    window_seconds: int,
    lease_seconds: int,
    scope: str,
) -> Reservation:
    """Atomically reserve an attempt slot or raise RateLimitExceeded."""
    reservation = limiter.reserve(key, limit, window_seconds, lease_seconds)
    _raise_if_blocked(scope, key, reservation)
    return reservation
