"""Tests for Pydantic Settings configuration validation."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_settings_builds_encoded_urls() -> None:
    """Constructed Postgres and Redis URLs encode special characters safely."""
    settings = Settings(
        POSTGRES_USER="fin@user",
        POSTGRES_PASSWORD="p@ss/word#1",
        POSTGRES_HOST="db.internal",
        POSTGRES_PORT=5432,
        POSTGRES_DB="finpilot",
        REDIS_HOST="redis.internal",
        REDIS_PORT=6379,
        REDIS_DB=2,
        REDIS_PASSWORD="sec@ret/pw",
    )

    assert settings.sqlalchemy_database_url == (
        "postgresql+asyncpg://fin%40user:p%40ss%2Fword%231@db.internal:5432/finpilot"
    )
    assert settings.effective_redis_url == "redis://:sec%40ret%2Fpw@redis.internal:6379/2"


def test_settings_explicit_url_overrides() -> None:
    """Explicit DATABASE_URL and REDIS_URL take precedence over component fields."""
    settings = Settings(
        DATABASE_URL="postgresql://user:pass@localhost:5432/custom",
        REDIS_URL="redis://localhost:6380/1",
    )

    assert (
        settings.sqlalchemy_database_url == "postgresql+asyncpg://user:pass@localhost:5432/custom"
    )
    assert settings.effective_redis_url == "redis://localhost:6380/1"


def test_settings_parses_cors_origins_formats() -> None:
    """CORS_ORIGINS accepts comma-separated strings and JSON arrays."""
    csv_settings = Settings(CORS_ORIGINS="http://localhost:3000, https://app.example.com")
    json_settings = Settings(CORS_ORIGINS='["http://localhost:3000", "http://127.0.0.1:3000"]')

    assert csv_settings.CORS_ORIGINS == ["http://localhost:3000", "https://app.example.com"]
    assert json_settings.CORS_ORIGINS == ["http://localhost:3000", "http://127.0.0.1:3000"]


def test_settings_rejects_invalid_values() -> None:
    """Invalid prefixes, schemes, or log levels fail explicit validation."""
    with pytest.raises(ValidationError):
        Settings(API_V1_PREFIX="api/v1")

    with pytest.raises(ValidationError):
        Settings(DATABASE_URL="mysql://user:pass@localhost/db")

    with pytest.raises(ValidationError):
        Settings(REDIS_URL="http://localhost:6379/0")

    with pytest.raises(ValidationError):
        Settings(LOG_LEVEL="VERBOSE")  # type: ignore[arg-type]
