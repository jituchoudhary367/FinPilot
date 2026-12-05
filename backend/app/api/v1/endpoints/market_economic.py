"""Workspace-scoped market data and economic indicator endpoints."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.permissions import Permission
from app.core.reference_data import (
    EconomicFrequency,
    GeographicScope,
    MarketDataFrequency,
    MetricUnit,
)
from app.db.session import get_db_session
from app.models.economic_indicator import EconomicIndicator
from app.models.market_data import MarketData
from app.schemas.common import PaginatedResponse
from app.schemas.economic_indicator import (
    EconomicIndicatorCreateRequest,
    EconomicIndicatorResponse,
)
from app.schemas.market_data import MarketDataCreateRequest, MarketDataResponse
from app.services.economic_data_service import (
    create_economic_indicator,
    list_economic_indicators,
)
from app.services.market_data_service import create_market_data, list_market_data

market_economic_router = APIRouter(tags=["Market & Economic Data"])


def _to_market_response(obs: MarketData) -> MarketDataResponse:
    return MarketDataResponse(
        id=obs.id,
        workspace_id=obs.workspace_id,
        security_id=obs.security_id,
        observation_timestamp=obs.observation_timestamp,
        open_price=obs.open_price,
        high_price=obs.high_price,
        low_price=obs.low_price,
        close_price=obs.close_price,
        adjusted_close=obs.adjusted_close,
        volume=obs.volume,
        currency=obs.currency,
        data_frequency=MarketDataFrequency(obs.data_frequency),
        source_id=obs.source_id,
        evidence_id=obs.evidence_id,
        created_at=obs.created_at,
    )


def _to_economic_response(ind: EconomicIndicator) -> EconomicIndicatorResponse:
    return EconomicIndicatorResponse(
        id=ind.id,
        workspace_id=ind.workspace_id,
        indicator_code=ind.indicator_code,
        indicator_name=ind.indicator_name,
        country_code=ind.country_code,
        geographic_scope=GeographicScope(ind.geographic_scope),
        observation_period=ind.observation_period,
        period_start=ind.period_start,
        period_end=ind.period_end,
        value=ind.value,
        unit=MetricUnit(ind.unit),
        currency=ind.currency,
        frequency=EconomicFrequency(ind.frequency),
        publication_date=ind.publication_date,
        revision_number=ind.revision_number,
        source_id=ind.source_id,
        evidence_id=ind.evidence_id,
        created_at=ind.created_at,
    )


@market_economic_router.post(
    "/market-data",
    response_model=MarketDataResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a workspace market observation",
)
async def create_market_data_endpoint(
    payload: MarketDataCreateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> MarketDataResponse:
    obs = await create_market_data(db, workspace_id=ctx.workspace.id, payload=payload)
    return _to_market_response(obs)


@market_economic_router.get(
    "/market-data",
    response_model=PaginatedResponse[MarketDataResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace market observations",
)
async def list_market_data_endpoint(
    security_id: UUID | None = Query(default=None),
    data_frequency: MarketDataFrequency | None = Query(default=None),
    source_id: UUID | None = Query(default=None),
    start_timestamp: datetime | None = Query(default=None),
    end_timestamp: datetime | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[MarketDataResponse]:
    items, total = await list_market_data(
        db,
        workspace_id=ctx.workspace.id,
        security_id=security_id,
        data_frequency=data_frequency,
        source_id=source_id,
        start_timestamp=start_timestamp,
        end_timestamp=end_timestamp,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_market_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@market_economic_router.post(
    "/economic-indicators",
    response_model=EconomicIndicatorResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record a workspace macroeconomic observation",
)
async def create_economic_indicator_endpoint(
    payload: EconomicIndicatorCreateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> EconomicIndicatorResponse:
    ind = await create_economic_indicator(db, workspace_id=ctx.workspace.id, payload=payload)
    return _to_economic_response(ind)


@market_economic_router.get(
    "/economic-indicators",
    response_model=PaginatedResponse[EconomicIndicatorResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace macroeconomic observations",
)
async def list_economic_indicators_endpoint(
    indicator_code: str | None = Query(default=None),
    country_code: str | None = Query(default=None),
    geographic_scope: GeographicScope | None = Query(default=None),
    frequency: EconomicFrequency | None = Query(default=None),
    source_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[EconomicIndicatorResponse]:
    items, total = await list_economic_indicators(
        db,
        workspace_id=ctx.workspace.id,
        indicator_code=indicator_code,
        country_code=country_code,
        geographic_scope=geographic_scope,
        frequency=frequency,
        source_id=source_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_economic_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
