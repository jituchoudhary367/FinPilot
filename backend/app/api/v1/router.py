"""API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1.auth import auth_router
from app.api.v1.endpoints.companies import companies_router
from app.api.v1.endpoints.financial_data import financial_router
from app.api.v1.endpoints.market_economic import market_economic_router
from app.api.v1.endpoints.mcp import mcp_router
from app.api.v1.endpoints.operations import operations_router
from app.api.v1.endpoints.portfolios import portfolios_router
from app.api.v1.endpoints.processing import processing_router
from app.api.v1.endpoints.provenance import provenance_router
from app.api.v1.endpoints.quality import quality_router
from app.api.v1.endpoints.reports import reports_router
from app.api.v1.endpoints.research import research_router
from app.api.v1.health import v1_health_router
from app.api.v1.workspaces import workspaces_router

api_v1_router = APIRouter()
api_v1_router.include_router(v1_health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(workspaces_router)
api_v1_router.include_router(companies_router)
api_v1_router.include_router(financial_router)
api_v1_router.include_router(market_economic_router)
api_v1_router.include_router(portfolios_router)
api_v1_router.include_router(provenance_router)
api_v1_router.include_router(mcp_router)
api_v1_router.include_router(processing_router)
api_v1_router.include_router(research_router)
api_v1_router.include_router(quality_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(operations_router)
