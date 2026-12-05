"""Centralized application configuration using Pydantic Settings."""

import json
from functools import lru_cache
from typing import Literal
from urllib.parse import quote_plus

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded and validated from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "FinPilot"
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Backend API
    BACKEND_HOST: str = "0.0.0.0"  # noqa: S104
    BACKEND_PORT: int = Field(default=8000, ge=1, le=65535)
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])

    # PostgreSQL
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = Field(default=5432, ge=1, le=65535)
    POSTGRES_DB: str = "finpilot"
    POSTGRES_USER: str = "finpilot"
    POSTGRES_PASSWORD: str = "change_me_postgres_password"  # noqa: S105
    DATABASE_POOL_SIZE: int = Field(default=5, ge=1, le=100)
    DATABASE_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DATABASE_CONNECT_TIMEOUT: float = Field(default=5.0, gt=0, le=60.0)
    DATABASE_URL: str | None = None

    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = Field(default=6379, ge=1, le=65535)
    REDIS_DB: int = Field(default=0, ge=0, le=15)
    REDIS_PASSWORD: str | None = None
    REDIS_SOCKET_TIMEOUT: float = Field(default=3.0, gt=0, le=60.0)
    REDIS_CONNECT_TIMEOUT: float = Field(default=3.0, gt=0, le=60.0)
    REDIS_URL: str | None = None

    @field_validator("API_V1_PREFIX")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        """Ensure API prefix starts with a slash and has no trailing slash."""
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'")
        return cleaned.rstrip("/") or "/api/v1"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        """Accept either a JSON list string or a comma-separated list of origins."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON value must be a list")
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("CORS_ORIGINS must be a list or comma-separated string")

    @field_validator("POSTGRES_HOST", "POSTGRES_DB", "POSTGRES_USER", "REDIS_HOST")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        """Ensure required host/database identifiers are not blank."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value must not be empty")
        return cleaned

    @field_validator("DATABASE_URL", "REDIS_URL", "REDIS_PASSWORD", mode="before")
    @classmethod
    def empty_string_to_none(cls, value: object) -> object:
        """Normalize blank optional strings from env files to None."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def validate_database_and_redis_urls(self) -> "Settings":
        """Validate explicit database/Redis URLs if provided."""
        if self.DATABASE_URL is not None and not self.DATABASE_URL.startswith(
            ("postgresql+asyncpg://", "postgresql://")
        ):
            raise ValueError("DATABASE_URL must use a postgresql or postgresql+asyncpg scheme")
        if self.REDIS_URL is not None and not self.REDIS_URL.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must use a redis:// or rediss:// scheme")
        return self

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return the async SQLAlchemy database URL."""
        if self.DATABASE_URL:
            if self.DATABASE_URL.startswith("postgresql://"):
                return self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
            return self.DATABASE_URL
        user = quote_plus(self.POSTGRES_USER)
        password = quote_plus(self.POSTGRES_PASSWORD)
        return (
            f"postgresql+asyncpg://{user}:{password}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def effective_redis_url(self) -> str:
        """Return the configured Redis connection URL."""
        if self.REDIS_URL:
            return self.REDIS_URL
        if self.REDIS_PASSWORD:
            password = quote_plus(self.REDIS_PASSWORD)
            return f"redis://:{password}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
