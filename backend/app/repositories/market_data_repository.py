"""Workspace-scoped market data observation repository."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reference_data import MarketDataFrequency
from app.models.market_data import MarketData
from app.repositories.base import apply_exact_filters, paginate_scalars


class MarketDataRepository:
    """Persistence operations for workspace-scoped market observations."""

    async def list_in_workspace(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        security_id: UUID | None = None,
        data_frequency: MarketDataFrequency | None = None,
        source_id: UUID | None = None,
        start_timestamp: datetime | None = None,
        end_timestamp: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MarketData], int]:
        stmt = (
            select(MarketData)
            .where(MarketData.workspace_id == workspace_id)
            .order_by(MarketData.observation_timestamp.desc())
        )
        stmt = apply_exact_filters(
            stmt,
            [
                MarketData.security_id == security_id if security_id else None,
                MarketData.data_frequency == data_frequency.value if data_frequency else None,
                MarketData.source_id == source_id if source_id else None,
                MarketData.observation_timestamp >= start_timestamp if start_timestamp else None,
                MarketData.observation_timestamp <= end_timestamp if end_timestamp else None,
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create(self, db: AsyncSession, observation: MarketData) -> MarketData:
        db.add(observation)
        await db.flush()
        return observation
