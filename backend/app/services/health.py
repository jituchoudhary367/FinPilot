"""Health and dependency readiness service."""

import asyncio
from datetime import UTC, datetime

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.redis import check_redis_health
from app.db.session import check_database_health
from app.models.mcp_server import MCPServer
from app.schemas.health import (
    DependenciesHealthResponse,
    DependencyCheck,
    HealthResponse,
    ReadinessResponse,
)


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


async def get_dependencies_status(
    settings: Settings,
    *,
    db_engine: AsyncEngine,
    redis_client: Redis,
    db_session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> tuple[bool, DependenciesHealthResponse]:
    """Inspect core required dependencies plus optional external integration status."""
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
    required_deps: dict[str, DependencyCheck] = {
        "database": db_check,
        "redis": redis_check,
    }

    # Check Celery Redis queue length / broker responsiveness cleanly without failing liveness.
    worker_queue_check = DependencyCheck(status="up", detail="eager_mode_enabled")
    if not settings.CELERY_TASK_ALWAYS_EAGER:
        if redis_check.status == "up":
            try:
                qlen = await redis_client.llen("celery")
                worker_queue_check = DependencyCheck(
                    status="up",
                    detail=f"celery_queue_depth={qlen}",
                )
            except Exception:
                worker_queue_check = DependencyCheck(
                    status="degraded",
                    detail="Unable to inspect celery queue depth",
                )
        else:
            worker_queue_check = DependencyCheck(
                status="down",
                detail="Celery broker unavailable (Redis down)",
            )

    # Summarize enabled external MCP servers safely (never leaks URLs or secrets).
    mcp_check = DependencyCheck(status="up", detail="no_enabled_servers")
    if db_check.status == "up" and db_session_factory is not None:
        try:
            async with db_session_factory() as db:
                total_enabled = int(
                    (
                        await db.scalar(
                            select(func.count(MCPServer.id)).where(MCPServer.is_enabled.is_(True))
                        )
                    )
                    or 0
                )
                degraded_or_err = int(
                    (
                        await db.scalar(
                            select(func.count(MCPServer.id)).where(
                                MCPServer.is_enabled.is_(True),
                                MCPServer.health_status.in_(("degraded", "error")),
                            )
                        )
                    )
                    or 0
                )
            if degraded_or_err > 0:
                mcp_check = DependencyCheck(
                    status="degraded",
                    detail=f"enabled={total_enabled},degraded={degraded_or_err}",
                )
            else:
                mcp_check = DependencyCheck(
                    status="up",
                    detail=f"enabled={total_enabled}",
                )
        except (SQLAlchemyError, OSError, TimeoutError):
            mcp_check = DependencyCheck(
                status="degraded",
                detail="MCP registry check skipped",
            )

    optional_deps: dict[str, DependencyCheck] = {
        "worker_broker": worker_queue_check,
        "mcp_providers": mcp_check,
    }

    core_ok = all(check.status == "up" for check in required_deps.values())
    optional_ok = all(check.status == "up" for check in optional_deps.values())
    overall_status = (
        "healthy" if (core_ok and optional_ok) else ("degraded" if core_ok else "unhealthy")
    )

    return core_ok, DependenciesHealthResponse(
        status=overall_status,
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(tz=UTC),
        required_dependencies=required_deps,
        optional_dependencies=optional_deps,
    )
