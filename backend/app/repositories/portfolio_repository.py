"""Workspace-scoped portfolio and holding repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.portfolio import Portfolio
from app.models.portfolio_holding import PortfolioHolding
from app.repositories.base import paginate_scalars


class PortfolioRepository:
    """Persistence operations for workspace-owned portfolios and holdings."""

    async def get_portfolio_in_workspace(
        self, db: AsyncSession, *, workspace_id: UUID, portfolio_id: UUID
    ) -> Portfolio | None:
        return await db.scalar(
            select(Portfolio).where(
                Portfolio.workspace_id == workspace_id,
                Portfolio.id == portfolio_id,
            )
        )

    async def list_portfolios_in_workspace(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Portfolio], int]:
        stmt = (
            select(Portfolio)
            .where(Portfolio.workspace_id == workspace_id)
            .order_by(Portfolio.created_at.desc())
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create_portfolio(self, db: AsyncSession, portfolio: Portfolio) -> Portfolio:
        db.add(portfolio)
        await db.flush()
        return portfolio

    async def list_holdings_in_portfolio(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        portfolio_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[PortfolioHolding], int]:
        stmt = (
            select(PortfolioHolding)
            .where(
                PortfolioHolding.workspace_id == workspace_id,
                PortfolioHolding.portfolio_id == portfolio_id,
            )
            .order_by(PortfolioHolding.created_at.asc())
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create_holding(self, db: AsyncSession, holding: PortfolioHolding) -> PortfolioHolding:
        db.add(holding)
        await db.flush()
        return holding
