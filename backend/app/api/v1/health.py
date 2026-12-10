"""Health, liveness, readiness, and dependency operational endpoints."""

import hmac

from fastapi import APIRouter, Request, Response, status

from app.core.config import Settings
from app.core.errors import AppException
from app.observability.metrics import render_prometheus_metrics
from app.schemas.health import DependenciesHealthResponse, HealthResponse, ReadinessResponse
from app.services.health import get_dependencies_status, get_process_health, get_readiness_status

root_health_router = APIRouter(tags=["Health"])
v1_health_router = APIRouter(tags=["Health"])


def _get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


@root_health_router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Process liveness check",
)
@root_health_router.get(
    "/health/live",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Kubernetes/load-balancer liveness probe",
)
async def process_health(request: Request) -> HealthResponse:
    """Return process liveness status without checking external dependencies."""
    return get_process_health(_get_settings(request))


@root_health_router.get(
    "/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ReadinessResponse,
            "description": "One or more required dependencies are unavailable",
        }
    },
    summary="Dependency readiness check",
)
@root_health_router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ReadinessResponse,
            "description": "One or more required dependencies are unavailable",
        }
    },
    summary="Standardized readiness probe",
)
async def readiness_check(request: Request, response: Response) -> ReadinessResponse:
    """Verify PostgreSQL and Redis readiness before serving traffic."""
    settings = _get_settings(request)
    is_ready, payload = await get_readiness_status(
        settings,
        db_engine=request.app.state.db_engine,
        redis_client=request.app.state.redis_client,
    )
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload


@root_health_router.get(
    "/health/dependencies",
    response_model=DependenciesHealthResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": DependenciesHealthResponse,
            "description": "One or more required dependencies are down",
        }
    },
    summary="Core and optional dependency health check",
)
async def dependencies_health(request: Request, response: Response) -> DependenciesHealthResponse:
    """Report required and optional dependency status cleanly without leaking secrets."""
    settings = _get_settings(request)
    core_ok, payload = await get_dependencies_status(
        settings,
        db_engine=request.app.state.db_engine,
        redis_client=request.app.state.redis_client,
        db_session_factory=getattr(request.app.state, "db_session_factory", None),
    )
    if not core_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload


@v1_health_router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Versioned API health check",
)
async def api_v1_health(request: Request) -> HealthResponse:
    """Return versioned API health status."""
    return get_process_health(_get_settings(request))


@root_health_router.get(
    "/metrics",
    status_code=status.HTTP_200_OK,
    summary="Prometheus OpenMetrics telemetry exposition",
    include_in_schema=True,
)
async def prometheus_metrics(request: Request) -> Response:
    """Expose low-cardinality Prometheus metrics guarded by optional bearer token."""
    settings = _get_settings(request)
    if not settings.METRICS_ENABLED:
        raise AppException("Metrics endpoint disabled", status_code=404, code="metrics_disabled")
    if settings.METRICS_BEARER_TOKEN:
        auth_header = request.headers.get("Authorization", "")
        expected = f"Bearer {settings.METRICS_BEARER_TOKEN}"
        if not hmac.compare_digest(auth_header.encode("utf-8"), expected.encode("utf-8")):
            raise AppException(
                "Unauthorized metrics access",
                status_code=status.HTTP_401_UNAUTHORIZED,
                code="metrics_unauthorized",
            )
    payload, media_type = render_prometheus_metrics()
    return Response(content=payload, media_type=media_type)
