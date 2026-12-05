"""Shared pytest fixtures for FinPilot backend tests."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings."""
    return Settings(
        APP_NAME="FinPilot-Test",
        APP_ENV="test",
        APP_VERSION="0.1.0-test",
        LOG_LEVEL="WARNING",
        CORS_ORIGINS=["http://localhost:3000"],
        POSTGRES_HOST="localhost",
        POSTGRES_PORT=5432,
        POSTGRES_DB="finpilot_test",
        POSTGRES_USER="finpilot",
        POSTGRES_PASSWORD="test_password",
        REDIS_HOST="localhost",
        REDIS_PORT=6379,
        REDIS_DB=0,
    )


@pytest.fixture
async def client(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncClient]:
    """Provide an AsyncClient wired to the FastAPI app with mocked dependency probes."""
    from app.schemas.health import DependencyCheck

    monkeypatch.setattr(
        "app.main.check_database_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=1.0)),
    )
    monkeypatch.setattr(
        "app.main.check_redis_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=0.5)),
    )

    app = create_app(test_settings)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac
