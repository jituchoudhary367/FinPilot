"""Health and dependency readiness service."""

import asyncio
from datetime import UTC, datetime

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.db.redis import check_redis_health
from app.db.session import check_database_health
from app.schemas.health import DependencyCheck, HealthResponse, ReadinessResponse


def get_process_health(settings: Settings) -> HealthResponse:
    """Return basic liveness payload without external dependency checks."""
    return HealthResponse(
        status="ok",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(tz=UTC),
    )


async def get_readiness_status(
    settings: Settings,
    *,
    db_engine: AsyncEngine,
    redis_client: Redis,
) -> tuple[bool, ReadinessResponse]:
    """Verify required infrastructure dependencies and return readiness state."""
    db_check, redis_check = await asyncio.gather(
        check_database_health(
            db_engine,
            timeout_seconds=settings.DATABASE_CONNECT_TIMEOUT,
        ),
        check_redis_health(
            redis_client,
            timeout_seconds=settings.REDIS_SOCKET_TIMEOUT,
        ),
    )
    checks: dict[str, DependencyCheck] = {
        "database": db_check,
        "redis": redis_check,
    }
    is_ready = all(check.status == "up" for check in checks.values())
    payload = ReadinessResponse(
        status="ready" if is_ready else "not_ready",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(tz=UTC),
        checks=checks,
    )
    return is_ready, payload
