"""Workspace-scoped macroeconomic indicator repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reference_data import EconomicFrequency, GeographicScope
from app.models.economic_indicator import EconomicIndicator
from app.repositories.base import apply_exact_filters, paginate_scalars


class EconomicRepository:
    """Persistence operations for workspace-scoped economic indicators."""

    async def list_in_workspace(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        indicator_code: str | None = None,
        country_code: str | None = None,
        geographic_scope: GeographicScope | None = None,
        frequency: EconomicFrequency | None = None,
        source_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[EconomicIndicator], int]:
        stmt = (
            select(EconomicIndicator)
            .where(EconomicIndicator.workspace_id == workspace_id)
            .order_by(
                EconomicIndicator.observation_period.desc(),
                EconomicIndicator.revision_number.desc(),
            )
        )
        stmt = apply_exact_filters(
            stmt,
            [
                (
                    EconomicIndicator.indicator_code == indicator_code.strip().upper()
                    if indicator_code
                    else None
                ),
                (
                    EconomicIndicator.country_code == country_code.strip().upper()
                    if country_code
                    else None
                ),
                (
                    EconomicIndicator.geographic_scope == geographic_scope.value
                    if geographic_scope
                    else None
                ),
                EconomicIndicator.frequency == frequency.value if frequency else None,
                EconomicIndicator.source_id == source_id if source_id else None,
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create(self, db: AsyncSession, indicator: EconomicIndicator) -> EconomicIndicator:
        db.add(indicator)
        await db.flush()
        return indicator
