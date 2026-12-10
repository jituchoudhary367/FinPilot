"""Health and dependency readiness response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

DependencyStatus = Literal["up", "down", "degraded"]


class DependencyCheck(BaseModel):
    """Status report for an individual backend dependency."""

    status: DependencyStatus
    latency_ms: float | None = Field(default=None, ge=0)
    detail: str | None = None


class HealthResponse(BaseModel):
    """Response payload for process and versioned API health endpoints."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str
    timestamp: datetime


class ReadinessResponse(BaseModel):
    """Response payload for dependency readiness verification."""

    status: Literal["ready", "not_ready"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    checks: dict[str, DependencyCheck]


class DependenciesHealthResponse(BaseModel):
    """Response payload exposing core vs optional dependency operational state safely."""

    status: Literal["healthy", "degraded", "unhealthy"]
    service: str
    version: str
    environment: str
    timestamp: datetime
    required_dependencies: dict[str, DependencyCheck]
    optional_dependencies: dict[str, DependencyCheck]
