"""Workspace-scoped portfolio and holding endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.models.portfolio import Portfolio
from app.models.portfolio_holding import PortfolioHolding
from app.schemas.common import PaginatedResponse
from app.schemas.portfolio import (
    PortfolioCreateRequest,
    PortfolioHoldingCreateRequest,
    PortfolioHoldingResponse,
    PortfolioResponse,
)
from app.services.portfolio_service import (
    add_portfolio_holding,
    create_portfolio,
    get_portfolio,
    list_portfolio_holdings,
    list_portfolios,
)

portfolios_router = APIRouter(prefix="/portfolios", tags=["Portfolios"])


def _to_portfolio_response(portfolio: Portfolio) -> PortfolioResponse:
    return PortfolioResponse(
        id=portfolio.id,
        workspace_id=portfolio.workspace_id,
        name=portfolio.name,
        description=portfolio.description,
        base_currency=portfolio.base_currency,
        created_by=portfolio.created_by,
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at,
    )


def _to_holding_response(holding: PortfolioHolding) -> PortfolioHoldingResponse:
    return PortfolioHoldingResponse(
        id=holding.id,
        workspace_id=holding.workspace_id,
        portfolio_id=holding.portfolio_id,
        security_id=holding.security_id,
        quantity=holding.quantity,
        average_purchase_price=holding.average_purchase_price,
        currency=holding.currency,
        acquisition_date=holding.acquisition_date,
        created_at=holding.created_at,
        updated_at=holding.updated_at,
    )


@portfolios_router.post(
    "",
    response_model=PortfolioResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a workspace portfolio",
)
async def create_portfolio_endpoint(
    payload: PortfolioCreateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> PortfolioResponse:
    portfolio = await create_portfolio(
        db, workspace_id=ctx.workspace.id, actor_user_id=ctx.user.id, payload=payload
    )
    return _to_portfolio_response(portfolio)


@portfolios_router.get(
    "",
    response_model=PaginatedResponse[PortfolioResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace portfolios",
)
async def list_portfolios_endpoint(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[PortfolioResponse]:
    items, total = await list_portfolios(
        db, workspace_id=ctx.workspace.id, limit=limit, offset=offset
    )
    return PaginatedResponse(
        items=[_to_portfolio_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@portfolios_router.get(
    "/{portfolio_id}",
    response_model=PortfolioResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace portfolio details",
)
async def get_portfolio_endpoint(
    portfolio_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PortfolioResponse:
    portfolio = await get_portfolio(db, workspace_id=ctx.workspace.id, portfolio_id=portfolio_id)
    return _to_portfolio_response(portfolio)


@portfolios_router.post(
    "/{portfolio_id}/holdings",
    response_model=PortfolioHoldingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a holding to a workspace portfolio",
)
async def add_portfolio_holding_endpoint(
    portfolio_id: UUID,
    payload: PortfolioHoldingCreateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> PortfolioHoldingResponse:
    holding = await add_portfolio_holding(
        db, workspace_id=ctx.workspace.id, portfolio_id=portfolio_id, payload=payload
    )
    return _to_holding_response(holding)


@portfolios_router.get(
    "/{portfolio_id}/holdings",
    response_model=PaginatedResponse[PortfolioHoldingResponse],
    status_code=status.HTTP_200_OK,
    summary="List holdings in a workspace portfolio",
)
async def list_portfolio_holdings_endpoint(
    portfolio_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[PortfolioHoldingResponse]:
    items, total = await list_portfolio_holdings(
        db,
        workspace_id=ctx.workspace.id,
        portfolio_id=portfolio_id,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_holding_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
