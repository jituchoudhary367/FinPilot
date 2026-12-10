"""Asynchronous SQLAlchemy engine, session management, and tenant context helpers."""

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.schemas.health import DependencyCheck

logger = logging.getLogger(__name__)


def create_db_engine(settings: Settings) -> AsyncEngine:
    """Create a configured asynchronous SQLAlchemy engine using runtime privileges."""
    return create_async_engine(
        settings.runtime_database_url,
        echo=settings.DEBUG,
        pool_pre_ping=True,
        pool_size=settings.DATABASE_POOL_SIZE,
        max_overflow=settings.DATABASE_MAX_OVERFLOW,
        pool_recycle=settings.DATABASE_POOL_RECYCLE_SECONDS,
        pool_timeout=settings.DATABASE_POOL_TIMEOUT_SECONDS,
        connect_args={
            "timeout": settings.DATABASE_CONNECT_TIMEOUT,
            "server_settings": {
                "application_name": settings.APP_NAME,
                "statement_timeout": str(settings.DATABASE_STATEMENT_TIMEOUT_MS),
                "lock_timeout": str(settings.DATABASE_LOCK_TIMEOUT_MS),
            },
        },
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create an async session factory bound to the given engine."""
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


async def set_db_tenant_context(
    session: AsyncSession,
    *,
    user_id: UUID | None = None,
    workspace_id: UUID | None = None,
) -> None:
    """Bind transaction-scoped PostgreSQL RLS settings (SET LOCAL equivalent).

    Using `set_config(..., is_local=true)` ensures settings apply strictly to the
    active transaction and are automatically discarded when the connection returns
    to the pool.
    """
    await session.execute(
        text(
            "SELECT set_config('app.current_user_id', :uid, true), "
            "set_config('app.current_workspace_id', :wid, true)"
        ),
        {
            "uid": str(user_id) if user_id is not None else "",
            "wid": str(workspace_id) if workspace_id is not None else "",
        },
    )


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a managed AsyncSession per request."""
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.db_session_factory
    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def check_database_health(
    engine: AsyncEngine,
    *,
    timeout_seconds: float = 5.0,
) -> DependencyCheck:
    """Execute a lightweight query to verify PostgreSQL connectivity."""
    start = time.perf_counter()
    try:
        async with asyncio.timeout(timeout_seconds):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return DependencyCheck(status="up", latency_ms=latency_ms)
    except (SQLAlchemyError, OSError, TimeoutError) as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        logger.warning(
            "PostgreSQL readiness check failed",
            extra={"error_type": exc.__class__.__name__, "latency_ms": latency_ms},
        )
        return DependencyCheck(
            status="down",
            latency_ms=latency_ms,
            detail="PostgreSQL connection check failed",
        )
