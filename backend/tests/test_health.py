"""Tests for health, readiness, database, and Redis connectivity checks."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import status
from httpx import AsyncClient
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from app.db.redis import check_redis_health
from app.db.session import check_database_health
from app.schemas.health import DependencyCheck


async def test_process_health_returns_ok(client: AsyncClient) -> None:
    """GET /health reports process liveness without external dependencies."""
    response = await client.get("/health")
    body = response.json()

    assert response.status_code == status.HTTP_200_OK
    assert body["status"] == "ok"
    assert body["service"] == "FinPilot-Test"
    assert body["environment"] == "test"
    assert "timestamp" in body


async def test_api_v1_health_returns_ok(client: AsyncClient) -> None:
    """GET /api/v1/health reports versioned API liveness."""
    response = await client.get("/api/v1/health")
    body = response.json()

    assert response.status_code == status.HTTP_200_OK
    assert body["status"] == "ok"
    assert body["version"] == "0.1.0-test"


async def test_readiness_returns_200_when_dependencies_are_up(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET /ready returns 200 ready when PostgreSQL and Redis are healthy."""
    monkeypatch.setattr(
        "app.services.health.check_database_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=2.1)),
    )
    monkeypatch.setattr(
        "app.services.health.check_redis_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=0.8)),
    )

    response = await client.get("/ready")
    body = response.json()

    assert response.status_code == status.HTTP_200_OK
    assert body["status"] == "ready"
    assert body["checks"]["database"]["status"] == "up"
    assert body["checks"]["redis"]["status"] == "up"


async def test_readiness_returns_503_when_database_is_down(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET /ready returns 503 not_ready when PostgreSQL is unavailable."""
    monkeypatch.setattr(
        "app.services.health.check_database_health",
        AsyncMock(
            return_value=DependencyCheck(
                status="down",
                latency_ms=5.0,
                detail="PostgreSQL connection check failed",
            )
        ),
    )
    monkeypatch.setattr(
        "app.services.health.check_redis_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=0.8)),
    )

    response = await client.get("/ready")
    body = response.json()

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert body["status"] == "not_ready"
    assert body["checks"]["database"]["status"] == "down"
    assert body["checks"]["redis"]["status"] == "up"


async def test_readiness_returns_503_when_redis_is_down(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET /ready returns 503 not_ready when Redis is unavailable."""
    monkeypatch.setattr(
        "app.services.health.check_database_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=1.5)),
    )
    monkeypatch.setattr(
        "app.services.health.check_redis_health",
        AsyncMock(
            return_value=DependencyCheck(
                status="down",
                latency_ms=3.0,
                detail="Redis connection check failed",
            )
        ),
    )

    response = await client.get("/ready")
    body = response.json()

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert body["status"] == "not_ready"
    assert body["checks"]["database"]["status"] == "up"
    assert body["checks"]["redis"]["status"] == "down"


async def test_check_database_health_handles_sqlalchemy_error() -> None:
    """Database health check converts SQLAlchemyError into a down DependencyCheck."""
    mock_engine = MagicMock()
    mock_conn_ctx = AsyncMock()
    mock_conn_ctx.__aenter__.side_effect = SQLAlchemyError("connection refused")
    mock_engine.connect.return_value = mock_conn_ctx

    result = await check_database_health(mock_engine, timeout_seconds=1.0)

    assert result.status == "down"
    assert result.detail == "PostgreSQL connection check failed"


async def test_check_redis_health_handles_redis_error() -> None:
    """Redis health check converts RedisError into a down DependencyCheck."""
    mock_redis = AsyncMock()
    mock_redis.ping.side_effect = RedisError("connection refused")

    result = await check_redis_health(mock_redis, timeout_seconds=1.0)

    assert result.status == "down"
    assert result.detail == "Redis connection check failed"
