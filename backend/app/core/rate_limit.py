"""Authentication and global API rate limiting backed by Redis with an in-memory fallback."""

import logging
import time
from collections import defaultdict

from fastapi import Request, status
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings
from app.core.errors import AppException

logger = logging.getLogger(__name__)

_RATE_LIMIT_EXEMPT_PATHS: frozenset[str] = frozenset(
    {"/health", "/health/live", "/health/ready", "/ready", "/health/dependencies", "/metrics"}
)


class InMemoryRateLimiter:
    """Fallback fixed-window limiter used only when Redis is unavailable."""

    def __init__(self) -> None:
        self._buckets: dict[str, tuple[int, float]] = defaultdict(lambda: (0, 0.0))

    def increment_with_ttl(self, key: str, window_seconds: int) -> tuple[int, int]:
        now = time.monotonic()
        count, reset_at = self._buckets.get(key, (0, 0.0))
        if now >= reset_at:
            self._prune(now)
            self._buckets[key] = (1, now + window_seconds)
            return 1, window_seconds
        updated = count + 1
        self._buckets[key] = (updated, reset_at)
        remaining_secs = max(1, int(reset_at - now))
        return updated, remaining_secs

    def increment(self, key: str, window_seconds: int) -> int:
        count, _ = self.increment_with_ttl(key, window_seconds)
        return count

    def _prune(self, now: float) -> None:
        if len(self._buckets) > 2048:
            expired = [k for k, (_, exp) in self._buckets.items() if exp <= now]
            for k in expired:
                self._buckets.pop(k, None)


def get_client_ip(request: Request) -> str:
    """Extract client IP address safely for rate limiting and audit context."""
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        first_hop = forwarded_for.split(",", maxsplit=1)[0].strip()
        if first_hop:
            return first_hop[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return "unknown"


async def _increment_window(
    request: Request,
    *,
    key: str,
    window_seconds: int,
    scope: str,
) -> tuple[int, int]:
    redis_client: Redis | None = getattr(request.app.state, "redis_client", None)
    if redis_client is not None:
        try:
            count = int(await redis_client.incr(key))
            if count == 1:
                await redis_client.expire(key, window_seconds)
            ttl = int(await redis_client.ttl(key))
            return count, max(1, ttl if ttl > 0 else window_seconds)
        except (RedisError, OSError) as exc:
            logger.warning(
                "Redis rate limiter unavailable; using in-memory fallback",
                extra={"scope": scope, "error_type": exc.__class__.__name__},
            )

    limiter: InMemoryRateLimiter | None = getattr(request.app.state, "fallback_rate_limiter", None)
    if limiter is None:
        limiter = InMemoryRateLimiter()
        request.app.state.fallback_rate_limiter = limiter
    return limiter.increment_with_ttl(key, window_seconds)


async def enforce_auth_rate_limit(request: Request, scope: str) -> None:
    """Enforce strict rate limiting on authentication endpoints."""
    settings: Settings = request.app.state.settings
    max_attempts = settings.AUTH_RATE_LIMIT_MAX_ATTEMPTS
    window_seconds = settings.AUTH_RATE_LIMIT_WINDOW_SECONDS
    client_ip = get_client_ip(request)
    key = f"finpilot:ratelimit:auth:{scope}:{client_ip}"

    count, _ = await _increment_window(request, key=key, window_seconds=window_seconds, scope=scope)
    if count > max_attempts:
        raise AppException(
            "Too many authentication attempts. Please try again later.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="rate_limit_exceeded",
        )


async def enforce_api_rate_limit(request: Request) -> tuple[int, int, int] | None:
    """Enforce bounded per-IP API rate limiting and return (limit, remaining, reset_seconds)."""
    settings: Settings = request.app.state.settings
    if not settings.API_RATE_LIMIT_ENABLED:
        return None
    if request.url.path in _RATE_LIMIT_EXEMPT_PATHS:
        return None

    limit = settings.API_RATE_LIMIT_REQUESTS_PER_MINUTE
    window_seconds = 60
    client_ip = get_client_ip(request)
    key = f"finpilot:ratelimit:api:{client_ip}"
    count, reset_seconds = await _increment_window(
        request, key=key, window_seconds=window_seconds, scope="api"
    )
    remaining = max(0, limit - count)
    if count > limit:
        raise AppException(
            "API rate limit exceeded. Please retry after the reset window.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="api_rate_limit_exceeded",
        )
    return limit, remaining, reset_seconds
