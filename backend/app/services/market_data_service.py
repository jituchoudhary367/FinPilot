"""Workspace-scoped market data domain service."""

from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reference_data import MarketDataFrequency
from app.models.market_data import MarketData
from app.repositories.market_data_repository import MarketDataRepository
from app.schemas.market_data import MarketDataCreateRequest
from app.services.company_service import get_security
from app.services.validation_helpers import (
    handle_db_conflicts,
    require_source,
    require_workspace_evidence,
    validate_reference_codes,
)

_repo = MarketDataRepository()


async def create_market_data(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    payload: MarketDataCreateRequest,
) -> MarketData:
    """Persist a market observation linked to a security and source in the active workspace."""
    await get_security(db, workspace_id=workspace_id, security_id=payload.security_id)
    await validate_reference_codes(db, currency=payload.currency)
    await require_source(db, payload.source_id)
    await require_workspace_evidence(db, workspace_id=workspace_id, evidence_id=payload.evidence_id)

    observation = MarketData(
        workspace_id=workspace_id,
        security_id=payload.security_id,
        observation_timestamp=payload.observation_timestamp,
        open_price=payload.open_price,
        high_price=payload.high_price,
        low_price=payload.low_price,
        close_price=payload.close_price,
        adjusted_close=payload.adjusted_close,
        volume=payload.volume,
        currency=payload.currency,
        data_frequency=payload.data_frequency.value,
        source_id=payload.source_id,
        evidence_id=payload.evidence_id,
    )
    async with handle_db_conflicts(
        db,
        conflict_message=(
            "Market observation for this security, timestamp, frequency, and source already exists"
        ),
        conflict_code="market_data_duplicate_conflict",
    ):
        await _repo.create(db, observation)
    return observation


async def list_market_data(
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
    """List workspace-scoped market observations with filtering and pagination."""
    return await _repo.list_in_workspace(
        db,
        workspace_id=workspace_id,
        security_id=security_id,
        data_frequency=data_frequency,
        source_id=source_id,
        start_timestamp=start_timestamp,
        end_timestamp=end_timestamp,
        limit=limit,
        offset=offset,
    )
