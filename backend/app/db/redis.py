"""Asynchronous Redis client initialization, cleanup, and health checks."""

import asyncio
import logging
import time

from fastapi import Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import Settings
from app.schemas.health import DependencyCheck

logger = logging.getLogger(__name__)


def create_redis_client(settings: Settings) -> Redis:
    """Create an asynchronous Redis client with explicit timeouts."""
    return Redis.from_url(
        settings.effective_redis_url,
        decode_responses=True,
        socket_timeout=settings.REDIS_SOCKET_TIMEOUT,
        socket_connect_timeout=settings.REDIS_CONNECT_TIMEOUT,
        health_check_interval=30,
    )


async def close_redis_client(client: Redis) -> None:
    """Close the Redis client connection pool gracefully."""
    try:
        await client.aclose()
    except (RedisError, OSError) as exc:
        logger.warning(
            "Error while closing Redis client",
            extra={"error_type": exc.__class__.__name__},
        )


def get_redis_client(request: Request) -> Redis:
    """FastAPI dependency returning the application's Redis client."""
    client: Redis = request.app.state.redis_client
    return client


async def check_redis_health(
    client: Redis,
    *,
    timeout_seconds: float = 3.0,
) -> DependencyCheck:
    """Ping Redis to verify connectivity within the configured timeout."""
    start = time.perf_counter()
    try:
        async with asyncio.timeout(timeout_seconds):
            pong = await client.ping()
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        if pong:
            return DependencyCheck(status="up", latency_ms=latency_ms)
        return DependencyCheck(
            status="down",
            latency_ms=latency_ms,
            detail="Redis ping returned falsy response",
        )
    except (RedisError, OSError, TimeoutError) as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.warning(
            "Redis readiness check failed",
            extra={"error_type": exc.__class__.__name__, "latency_ms": latency_ms},
        )
        return DependencyCheck(
            status="down",
            latency_ms=latency_ms,
            detail="Redis connection check failed",
        )
