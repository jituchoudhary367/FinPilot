"""Health and readiness endpoints."""

from fastapi import APIRouter, Request, Response, status

from app.core.config import Settings
from app.schemas.health import HealthResponse, ReadinessResponse
from app.services.health import get_process_health, get_readiness_status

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


@v1_health_router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Versioned API health check",
)
async def api_v1_health(request: Request) -> HealthResponse:
    """Return versioned API health status."""
    return get_process_health(_get_settings(request))
