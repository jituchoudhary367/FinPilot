"""Source registry and ingestion metadata domain services."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.core.reference_data import IngestionDataType, IngestionStatus, SourceType, TrustTier
from app.models.ingestion_record import IngestionRecord
from app.models.source import Source
from app.repositories.source_repository import IngestionRepository, SourceRepository
from app.schemas.ingestion import IngestionRecordCreateRequest
from app.schemas.source import SourceCreateRequest, SourceUpdateRequest
from app.services.audit import add_audit_event
from app.services.validation_helpers import handle_db_conflicts, require_source

_source_repo = SourceRepository()
_ingestion_repo = IngestionRepository()


async def create_source(
    db: AsyncSession,
    *,
    actor_user_id: UUID,
    workspace_id: UUID,
    payload: SourceCreateRequest,
    request_id: str | None,
) -> Source:
    """Register a new global data provider in the source registry."""
    existing = await _source_repo.get_by_provider_code(db, payload.provider_code)
    if existing is not None:
        raise AppException(
            "A source with this provider_code already exists",
            status_code=status.HTTP_409_CONFLICT,
            code="source_code_conflict",
        )

    source = Source(
        name=payload.name,
        provider_code=payload.provider_code,
        description=payload.description,
        source_type=payload.source_type.value,
        base_url=str(payload.base_url) if payload.base_url else None,
        trust_tier=payload.trust_tier.value,
        jurisdiction=payload.jurisdiction,
        documentation_url=str(payload.documentation_url) if payload.documentation_url else None,
        licensing_notes=payload.licensing_notes,
        redistribution_notes=payload.redistribution_notes,
        is_official_provider=payload.is_official_provider,
        is_active=True,
        created_by=actor_user_id,
    )
    async with handle_db_conflicts(
        db,
        conflict_message="A source with this provider_code already exists",
        conflict_code="source_code_conflict",
    ):
        await _source_repo.create(db, source)
        add_audit_event(
            db,
            action="source.created",
            outcome="success",
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            resource_type="source",
            resource_id=str(source.id),
            request_id=request_id,
            metadata={
                "provider_code": source.provider_code,
                "trust_tier": source.trust_tier,
            },
        )
    return source


async def get_source(db: AsyncSession, *, source_id: UUID) -> Source:
    """Retrieve a global source definition or raise 404."""
    source = await _source_repo.get_by_id(db, source_id)
    if source is None:
        raise AppException(
            "Source not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="source_not_found",
        )
    return source


async def list_sources(
    db: AsyncSession,
    *,
    trust_tier: TrustTier | None = None,
    source_type: SourceType | None = None,
    is_active: bool | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Source], int]:
    """List global source definitions with optional trust-tier and status filters."""
    return await _source_repo.list_sources(
        db,
        trust_tier=trust_tier,
        source_type=source_type,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )


async def update_source(
    db: AsyncSession,
    *,
    actor_user_id: UUID,
    workspace_id: UUID,
    source_id: UUID,
    payload: SourceUpdateRequest,
    request_id: str | None,
) -> Source:
    """Update mutable attributes or activation state of a registered source."""
    source = await get_source(db, source_id=source_id)
    fields_set = payload.model_fields_set

    if "name" in fields_set and payload.name is not None:
        source.name = payload.name.strip()
    if "description" in fields_set and payload.description is not None:
        source.description = payload.description.strip()
    if "source_type" in fields_set and payload.source_type is not None:
        source.source_type = payload.source_type.value
    if "base_url" in fields_set:
        source.base_url = str(payload.base_url) if payload.base_url else None
    if "trust_tier" in fields_set and payload.trust_tier is not None:
        source.trust_tier = payload.trust_tier.value
    if "jurisdiction" in fields_set:
        source.jurisdiction = payload.jurisdiction
    if "documentation_url" in fields_set:
        source.documentation_url = (
            str(payload.documentation_url) if payload.documentation_url else None
        )
    if "licensing_notes" in fields_set:
        source.licensing_notes = payload.licensing_notes
    if "redistribution_notes" in fields_set:
        source.redistribution_notes = payload.redistribution_notes
    if "is_official_provider" in fields_set and payload.is_official_provider is not None:
        source.is_official_provider = payload.is_official_provider
    if "is_active" in fields_set and payload.is_active is not None:
        source.is_active = payload.is_active

    source.updated_at = datetime.now(tz=UTC)
    add_audit_event(
        db,
        action="source.updated",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="source",
        resource_id=str(source.id),
        request_id=request_id,
        metadata={"changed_fields": sorted(fields_set)},
    )
    await db.flush()
    await db.commit()
    return source


async def create_ingestion_record(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    payload: IngestionRecordCreateRequest,
    request_id: str | None,
) -> IngestionRecord:
    """Persist ingestion job execution metadata (without running ingestion workers)."""
    await require_source(db, payload.source_id)

    record = IngestionRecord(
        workspace_id=workspace_id,
        source_id=payload.source_id,
        data_type=payload.data_type.value,
        status=payload.status.value,
        started_at=payload.started_at or datetime.now(tz=UTC),
        completed_at=payload.completed_at,
        records_processed=payload.records_processed,
        records_failed=payload.records_failed,
        error_summary=payload.error_summary,
        metadata_json=payload.metadata,
        created_by=actor_user_id,
    )
    await _ingestion_repo.create(db, record)
    add_audit_event(
        db,
        action="ingestion_metadata.created",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="ingestion_record",
        resource_id=str(record.id),
        request_id=request_id,
        metadata={"data_type": record.data_type, "status": record.status},
    )
    await db.commit()
    return record


async def get_ingestion_record(
    db: AsyncSession, *, workspace_id: UUID, ingestion_id: UUID
) -> IngestionRecord:
    """Retrieve a workspace-scoped ingestion metadata record."""
    record = await _ingestion_repo.get_in_workspace(
        db, workspace_id=workspace_id, ingestion_id=ingestion_id
    )
    if record is None:
        raise AppException(
            "Ingestion record not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="ingestion_not_found",
        )
    return record


async def list_ingestion_records(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    source_id: UUID | None = None,
    data_type: IngestionDataType | None = None,
    status_filter: IngestionStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[IngestionRecord], int]:
    """List workspace-scoped ingestion metadata records."""
    return await _ingestion_repo.list_in_workspace(
        db,
        workspace_id=workspace_id,
        source_id=source_id,
        data_type=data_type,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
