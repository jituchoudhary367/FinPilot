"""API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1.auth import auth_router
from app.api.v1.health import v1_health_router
from app.api.v1.workspaces import workspaces_router

api_v1_router = APIRouter()
api_v1_router.include_router(v1_health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(workspaces_router)
