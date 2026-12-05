"""Workspace-scoped economic indicator domain service."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reference_data import EconomicFrequency, GeographicScope
from app.models.economic_indicator import EconomicIndicator
from app.repositories.economic_repository import EconomicRepository
from app.schemas.economic_indicator import EconomicIndicatorCreateRequest
from app.services.validation_helpers import (
    handle_db_conflicts,
    require_source,
    require_workspace_evidence,
    validate_reference_codes,
)

_repo = EconomicRepository()


async def create_economic_indicator(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    payload: EconomicIndicatorCreateRequest,
) -> EconomicIndicator:
    """Persist a macroeconomic observation preserving revision history and provenance."""
    await validate_reference_codes(
        db,
        country=payload.country_code,
        currency=payload.currency,
    )
    await require_source(db, payload.source_id)
    await require_workspace_evidence(db, workspace_id=workspace_id, evidence_id=payload.evidence_id)

    indicator = EconomicIndicator(
        workspace_id=workspace_id,
        indicator_code=payload.indicator_code,
        indicator_name=payload.indicator_name,
        country_code=payload.country_code,
        geographic_scope=payload.geographic_scope.value,
        observation_period=payload.observation_period,
        period_start=payload.period_start,
        period_end=payload.period_end,
        value=payload.value,
        unit=payload.unit.value,
        currency=payload.currency,
        frequency=payload.frequency.value,
        publication_date=payload.publication_date,
        revision_number=payload.revision_number,
        source_id=payload.source_id,
        evidence_id=payload.evidence_id,
    )
    async with handle_db_conflicts(
        db,
        conflict_message="Economic indicator revision already exists in this workspace",
        conflict_code="economic_indicator_duplicate_conflict",
    ):
        await _repo.create(db, indicator)
    return indicator


async def list_economic_indicators(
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
    """List workspace-scoped economic indicators with filtering and pagination."""
    return await _repo.list_in_workspace(
        db,
        workspace_id=workspace_id,
        indicator_code=indicator_code,
        country_code=country_code,
        geographic_scope=geographic_scope,
        frequency=frequency,
        source_id=source_id,
        limit=limit,
        offset=offset,
    )
