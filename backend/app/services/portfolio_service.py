"""Workspace-scoped portfolio and holding domain services."""

from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.models.portfolio import Portfolio
from app.models.portfolio_holding import PortfolioHolding
from app.repositories.portfolio_repository import PortfolioRepository
from app.schemas.portfolio import PortfolioCreateRequest, PortfolioHoldingCreateRequest
from app.services.company_service import get_security
from app.services.validation_helpers import (
    handle_db_conflicts,
    validate_reference_codes,
)

_repo = PortfolioRepository()


async def create_portfolio(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    payload: PortfolioCreateRequest,
) -> Portfolio:
    """Create a workspace-owned portfolio."""
    await validate_reference_codes(db, currency=payload.base_currency)

    portfolio = Portfolio(
        workspace_id=workspace_id,
        name=payload.name,
        description=payload.description,
        base_currency=payload.base_currency,
        created_by=actor_user_id,
    )
    async with handle_db_conflicts(
        db,
        conflict_message="A portfolio with this name already exists in this workspace",
        conflict_code="portfolio_duplicate_conflict",
    ):
        await _repo.create_portfolio(db, portfolio)
    return portfolio


async def get_portfolio(db: AsyncSession, *, workspace_id: UUID, portfolio_id: UUID) -> Portfolio:
    """Retrieve a workspace-scoped portfolio or raise 404."""
    portfolio = await _repo.get_portfolio_in_workspace(
        db, workspace_id=workspace_id, portfolio_id=portfolio_id
    )
    if portfolio is None:
        raise AppException(
            "Portfolio not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="portfolio_not_found",
        )
    return portfolio


async def list_portfolios(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Portfolio], int]:
    """List workspace-scoped portfolios with pagination."""
    return await _repo.list_portfolios_in_workspace(
        db, workspace_id=workspace_id, limit=limit, offset=offset
    )


async def add_portfolio_holding(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    portfolio_id: UUID,
    payload: PortfolioHoldingCreateRequest,
) -> PortfolioHolding:
    """Create a holding inside a portfolio, enforcing same-workspace security ownership."""
    await get_portfolio(db, workspace_id=workspace_id, portfolio_id=portfolio_id)
    await get_security(db, workspace_id=workspace_id, security_id=payload.security_id)
    await validate_reference_codes(db, currency=payload.currency)

    holding = PortfolioHolding(
        workspace_id=workspace_id,
        portfolio_id=portfolio_id,
        security_id=payload.security_id,
        quantity=payload.quantity,
        average_purchase_price=payload.average_purchase_price,
        currency=payload.currency,
        acquisition_date=payload.acquisition_date,
    )
    async with handle_db_conflicts(
        db,
        conflict_message="Holding for this security already exists in this portfolio",
        conflict_code="portfolio_holding_duplicate_conflict",
    ):
        await _repo.create_holding(db, holding)
    return holding


async def list_portfolio_holdings(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    portfolio_id: UUID,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[PortfolioHolding], int]:
    """List holdings belonging to a workspace portfolio."""
    await get_portfolio(db, workspace_id=workspace_id, portfolio_id=portfolio_id)
    return await _repo.list_holdings_in_portfolio(
        db,
        workspace_id=workspace_id,
        portfolio_id=portfolio_id,
        limit=limit,
        offset=offset,
    )
