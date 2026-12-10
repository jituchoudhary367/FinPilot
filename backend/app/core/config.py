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
    APP_VERSION: str = "0.2.0"
    DEBUG: bool = False
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOG_REDACTION_ENABLED: bool = True

    # Backend API & Edge Security
    BACKEND_HOST: str = "0.0.0.0"  # noqa: S104
    BACKEND_PORT: int = Field(default=8000, ge=1, le=65535)
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    CORS_ALLOW_METHODS: list[str] = Field(
        default_factory=lambda: ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    )
    CORS_ALLOW_HEADERS: list[str] = Field(
        default_factory=lambda: [
            "Accept",
            "Authorization",
            "Content-Type",
            "X-CSRF-Token",
            "X-Workspace-ID",
            "X-Request-ID",
            "traceparent",
        ]
    )
    TRUSTED_HOSTS: list[str] = Field(default_factory=lambda: ["*"])
    REQUEST_MAX_BODY_BYTES: int = Field(default=2_097_152, ge=1024, le=52_428_800)
    API_RATE_LIMIT_ENABLED: bool = True
    API_RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(default=600, ge=10, le=50000)
    ENABLE_SECURITY_HEADERS: bool = True

    # PostgreSQL (migration/owner credentials and runtime non-superuser role)
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = Field(default=5432, ge=1, le=65535)
    POSTGRES_DB: str = "finpilot"
    POSTGRES_USER: str = "finpilot"
    POSTGRES_PASSWORD: str = "change_me_postgres_password"  # noqa: S105
    APP_DB_USER: str = "finpilot_app"
    APP_DB_PASSWORD: str = "change_me_app_db_password"  # noqa: S105
    DATABASE_POOL_SIZE: int = Field(default=5, ge=1, le=100)
    DATABASE_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DATABASE_POOL_RECYCLE_SECONDS: int = Field(default=1800, ge=60, le=86400)
    DATABASE_POOL_TIMEOUT_SECONDS: float = Field(default=10.0, gt=0, le=60.0)
    DATABASE_CONNECT_TIMEOUT: float = Field(default=5.0, gt=0, le=60.0)
    DATABASE_STATEMENT_TIMEOUT_MS: int = Field(default=30000, ge=1000, le=300000)
    DATABASE_LOCK_TIMEOUT_MS: int = Field(default=5000, ge=500, le=60000)
    DATABASE_URL: str | None = None

    # Redis
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = Field(default=6379, ge=1, le=65535)
    REDIS_DB: int = Field(default=0, ge=0, le=15)
    REDIS_PASSWORD: str | None = None
    REDIS_SOCKET_TIMEOUT: float = Field(default=3.0, gt=0, le=60.0)
    REDIS_CONNECT_TIMEOUT: float = Field(default=3.0, gt=0, le=60.0)
    REDIS_URL: str | None = None

    # Authentication, Sessions & Security
    JWT_SECRET_KEY: str = Field(
        default="change_me_dev_jwt_secret_key_at_least_32_bytes",  # noqa: S105
        min_length=32,
    )
    TOKEN_HASH_SECRET: str = Field(
        default="change_me_dev_token_hash_secret_32_bytes",  # noqa: S105
        min_length=32,
    )
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    JWT_ISSUER: str = "finpilot"
    JWT_AUDIENCE: str = "finpilot-api"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1, le=1440)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=90)
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    AUTH_RATE_LIMIT_MAX_ATTEMPTS: int = Field(default=10, ge=1, le=1000)
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1, le=3600)

    # Centralized MCP Gateway (Phase 4)
    MCP_CREDENTIAL_ENCRYPTION_KEY: str = Field(
        default="change_me_dev_mcp_encryption_secret_32_bytes",  # noqa: S105
        min_length=32,
    )
    MCP_CONNECT_TIMEOUT_SECONDS: float = Field(default=10.0, gt=0, le=120.0)
    MCP_EXECUTE_TIMEOUT_SECONDS: float = Field(default=15.0, gt=0, le=120.0)
    MCP_REQUEST_DEADLINE_SECONDS: float = Field(default=30.0, gt=0, le=300.0)
    MCP_MAX_PAYLOAD_BYTES: int = Field(default=65536, ge=1024, le=1048576)
    MCP_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    MCP_CIRCUIT_FAILURE_THRESHOLD: int = Field(default=5, ge=1, le=50)
    MCP_CIRCUIT_RECOVERY_SECONDS: float = Field(default=30.0, gt=1.0, le=600.0)
    MCP_DEFAULT_CACHE_TTL_SECONDS: int = Field(default=300, ge=0, le=86400)
    MCP_ALLOWED_REMOTE_HOSTS: list[str] = Field(default_factory=lambda: ["mcp.alphavantage.co"])
    MCP_ALLOWED_STDIO_EXECUTABLES: list[str] = Field(default_factory=lambda: ["python", "python3"])
    MCP_ALLOWED_STDIO_SCRIPT_PREFIXES: list[str] = Field(default_factory=lambda: ["app.mcp."])

    # Agent Runtime & Orchestrator (Phase 6)
    CELERY_BROKER_URL: str | None = None
    CELERY_RESULT_BACKEND: str | None = None
    CELERY_TASK_ALWAYS_EAGER: bool = False
    CELERY_BROKER_USE_SSL: bool = False
    ORCHESTRATOR_MAX_CONCURRENT_RUNS: int = Field(default=20, ge=1, le=500)
    ORCHESTRATOR_WORKSPACE_CONCURRENCY: int = Field(default=4, ge=1, le=64)
    ORCHESTRATOR_DEFAULT_AGENT_TIMEOUT_SECONDS: float = Field(default=30.0, gt=0, le=600.0)
    ORCHESTRATOR_WORKFLOW_DEADLINE_SECONDS: float = Field(default=180.0, gt=0, le=3600.0)
    ORCHESTRATOR_MAX_RETRIES: int = Field(default=2, ge=0, le=10)
    ORCHESTRATOR_RETRY_BACKOFF_SECONDS: float = Field(default=0.25, ge=0.0, le=60.0)
    ORCHESTRATOR_DEFAULT_COST_BUDGET_USD: float = Field(default=5.0, ge=0.0, le=1000.0)
    ORCHESTRATOR_DEFAULT_MAX_STEPS: int = Field(default=25, ge=1, le=200)

    # Observability & Resource Budgets (Phase 10)
    METRICS_ENABLED: bool = True
    METRICS_BEARER_TOKEN: str | None = None
    WORKSPACE_DAILY_TOKEN_BUDGET: int = Field(default=500_000, ge=1000, le=100_000_000)
    MAX_EXPORT_BYTES: int = Field(default=26_214_400, ge=65536, le=209_715_200)

    # Provider-Independent LLM Layer (Phase 6)
    LLM_ENABLED: bool = False
    LLM_PROVIDER: Literal["mock", "openai", "anthropic", "gemini", "ollama"] = "mock"
    LLM_MODEL: str = "finpilot-mock-structured-v1"
    LLM_API_KEY: str | None = None
    LLM_BASE_URL: str | None = None
    LLM_TIMEOUT_SECONDS: float = Field(default=30.0, gt=0, le=300.0)
    LLM_ALLOW_FALLBACK: bool = False
    LLM_FALLBACK_PROVIDER: Literal["mock", "openai", "anthropic", "gemini", "ollama"] | None = None
    LLM_FALLBACK_MODEL: str | None = None

    @field_validator("API_V1_PREFIX")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        """Ensure API prefix starts with a slash and has no trailing slash."""
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'")
        return cleaned.rstrip("/") or "/api/v1"

    @field_validator(
        "CORS_ORIGINS",
        "CORS_ALLOW_METHODS",
        "CORS_ALLOW_HEADERS",
        "TRUSTED_HOSTS",
        "MCP_ALLOWED_REMOTE_HOSTS",
        "MCP_ALLOWED_STDIO_EXECUTABLES",
        "MCP_ALLOWED_STDIO_SCRIPT_PREFIXES",
        mode="before",
    )
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        """Accept either a JSON list string or a comma-separated list of values."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed = json.loads(stripped)
                if not isinstance(parsed, list):
                    raise ValueError("JSON list configuration must be an array")
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("List setting must be a list or comma-separated string")

    @field_validator(
        "POSTGRES_HOST",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "APP_DB_USER",
        "REDIS_HOST",
        "JWT_ISSUER",
        "JWT_AUDIENCE",
    )
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        """Ensure required host/database/token identifiers are not blank."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Value must not be empty")
        return cleaned

    @field_validator(
        "DATABASE_URL",
        "REDIS_URL",
        "REDIS_PASSWORD",
        "CELERY_BROKER_URL",
        "CELERY_RESULT_BACKEND",
        "METRICS_BEARER_TOKEN",
        "LLM_API_KEY",
        "LLM_BASE_URL",
        "LLM_FALLBACK_PROVIDER",
        "LLM_FALLBACK_MODEL",
        mode="before",
    )
    @classmethod
    def empty_string_to_none(cls, value: object) -> object:
        """Normalize blank optional strings from env files to None."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def validate_database_and_security_settings(self) -> "Settings":
        """Validate explicit URLs and strict staging/production security requirements."""
        if self.DATABASE_URL is not None and not self.DATABASE_URL.startswith(
            ("postgresql+asyncpg://", "postgresql://")
        ):
            raise ValueError("DATABASE_URL must use a postgresql or postgresql+asyncpg scheme")
        if self.REDIS_URL is not None and not self.REDIS_URL.startswith(("redis://", "rediss://")):
            raise ValueError("REDIS_URL must use a redis:// or rediss:// scheme")
        for label, celery_url in (
            ("CELERY_BROKER_URL", self.CELERY_BROKER_URL),
            ("CELERY_RESULT_BACKEND", self.CELERY_RESULT_BACKEND),
        ):
            if celery_url is not None and not celery_url.startswith(
                ("redis://", "rediss://", "memory://", "rpc://")
            ):
                raise ValueError(f"{label} must use a supported scheme")
        if self.COOKIE_SAMESITE == "none" and not self.COOKIE_SECURE:
            raise ValueError("COOKIE_SECURE must be true when COOKIE_SAMESITE is 'none'")

        if self.APP_ENV in ("staging", "production"):
            placeholder_checks = (
                ("JWT_SECRET_KEY", self.JWT_SECRET_KEY),
                ("TOKEN_HASH_SECRET", self.TOKEN_HASH_SECRET),
                ("MCP_CREDENTIAL_ENCRYPTION_KEY", self.MCP_CREDENTIAL_ENCRYPTION_KEY),
                ("POSTGRES_PASSWORD", self.POSTGRES_PASSWORD),
                ("APP_DB_PASSWORD", self.APP_DB_PASSWORD),
            )
            for name, val in placeholder_checks:
                if "change_me" in val.lower() or len(val) < 12:
                    raise ValueError(f"{name} must not use placeholder or short dev values")

        if self.APP_ENV == "production":
            if self.DEBUG:
                raise ValueError("DEBUG must be false in production")
            if not self.COOKIE_SECURE:
                raise ValueError("COOKIE_SECURE must be true in production")
            if self.CELERY_TASK_ALWAYS_EAGER:
                raise ValueError("CELERY_TASK_ALWAYS_EAGER must be false in production")
            redis_has_auth = bool(self.REDIS_PASSWORD) or (
                self.REDIS_URL is not None and "@" in self.REDIS_URL
            )
            if not redis_has_auth:
                raise ValueError("REDIS_PASSWORD (or authenticated REDIS_URL) is required in prod")
            if "*" in self.TRUSTED_HOSTS or not self.TRUSTED_HOSTS:
                raise ValueError("TRUSTED_HOSTS must specify explicit hostnames in production")
            if not self.CORS_ORIGINS or "*" in self.CORS_ORIGINS:
                raise ValueError("CORS_ORIGINS must specify explicit HTTPS origins in production")
            for origin in self.CORS_ORIGINS:
                if not origin.startswith("https://"):
                    raise ValueError(f"Production CORS origin must use HTTPS: {origin}")
            if self.METRICS_ENABLED and (
                not self.METRICS_BEARER_TOKEN or len(self.METRICS_BEARER_TOKEN) < 24
            ):
                raise ValueError("METRICS_BEARER_TOKEN (>=24 chars) required when METRICS_ENABLED")
        return self

    def _build_postgres_url(self, user: str, password: str) -> str:
        encoded_user = quote_plus(user)
        encoded_password = quote_plus(password)
        return (
            f"postgresql+asyncpg://{encoded_user}:{encoded_password}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return the migration/owner async SQLAlchemy database URL."""
        if self.DATABASE_URL:
            if self.DATABASE_URL.startswith("postgresql://"):
                return self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
            return self.DATABASE_URL
        return self._build_postgres_url(self.POSTGRES_USER, self.POSTGRES_PASSWORD)

    @property
    def runtime_database_url(self) -> str:
        """Return the non-superuser runtime async SQLAlchemy database URL (RLS-enforced)."""
        if self.DATABASE_URL:
            if self.DATABASE_URL.startswith("postgresql://"):
                return self.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
            return self.DATABASE_URL
        return self._build_postgres_url(self.APP_DB_USER, self.APP_DB_PASSWORD)

    @property
    def effective_redis_url(self) -> str:
        """Return the configured Redis connection URL."""
        if self.REDIS_URL:
            return self.REDIS_URL
        if self.REDIS_PASSWORD:
            password = quote_plus(self.REDIS_PASSWORD)
            return f"redis://:{password}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @property
    def effective_celery_broker_url(self) -> str:
        """Return the configured Celery broker URL, defaulting to Redis."""
        return self.CELERY_BROKER_URL or self.effective_redis_url

    @property
    def effective_celery_result_backend(self) -> str:
        """Return the configured Celery result backend URL, defaulting to Redis."""
        return self.CELERY_RESULT_BACKEND or self.effective_redis_url


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
