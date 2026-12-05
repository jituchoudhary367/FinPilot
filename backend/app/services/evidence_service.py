"""Evidence and provenance registry service."""

import hmac
from uuid import UUID

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.core.reference_data import EvidenceEntityType, EvidenceType, EvidenceValidationStatus
from app.models.evidence import EvidenceRecord
from app.repositories.evidence_repository import EvidenceRepository
from app.schemas.evidence import EvidenceCreateRequest, EvidenceValidateRequest
from app.services.audit import add_audit_event
from app.services.validation_helpers import require_source

_repo = EvidenceRepository()


async def create_evidence(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    payload: EvidenceCreateRequest,
    request_id: str | None,
) -> EvidenceRecord:
    """Create a workspace-scoped evidence provenance record."""
    await require_source(db, payload.source_id)

    record = EvidenceRecord(
        workspace_id=workspace_id,
        source_id=payload.source_id,
        evidence_type=payload.evidence_type.value,
        entity_type=payload.entity_type.value,
        entity_id=payload.entity_id,
        external_id=payload.external_id,
        title=payload.title,
        source_url=str(payload.source_url) if payload.source_url else None,
        publication_date=payload.publication_date,
        retrieval_timestamp=payload.retrieval_timestamp,
        content_hash=payload.content_hash,
        content_reference=payload.content_reference,
        excerpt=payload.excerpt,
        metadata_json=payload.metadata,
        validation_status=payload.validation_status.value,
    )
    await _repo.create(db, record)
    add_audit_event(
        db,
        action="evidence.created",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="evidence_record",
        resource_id=str(record.id),
        request_id=request_id,
        metadata={
            "source_id": str(record.source_id),
            "validation_status": record.validation_status,
        },
    )
    await db.commit()
    return record


async def validate_evidence(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    evidence_id: UUID,
    payload: EvidenceValidateRequest,
    request_id: str | None,
) -> EvidenceRecord:
    """Verify content hash and backing content reference before marking evidence validated."""
    record = await get_evidence(db, workspace_id=workspace_id, evidence_id=evidence_id)

    if not record.content_hash or (not record.content_reference and not record.excerpt):
        raise AppException(
            "Evidence cannot be validated without a stored content_hash and content backing",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="evidence_missing_verification_material",
        )

    if not hmac.compare_digest(record.content_hash, payload.expected_content_hash):
        raise AppException(
            "Provided content hash does not match stored evidence hash",
            status_code=status.HTTP_409_CONFLICT,
            code="evidence_hash_mismatch",
        )

    record.validation_status = EvidenceValidationStatus.VALIDATED.value
    if payload.validation_notes:
        record.metadata_json = {
            **record.metadata_json,
            "validation_notes": payload.validation_notes,
        }

    add_audit_event(
        db,
        action="evidence.validated",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="evidence_record",
        resource_id=str(record.id),
        request_id=request_id,
    )
    await db.flush()
    await db.commit()
    return record


async def get_evidence(
    db: AsyncSession, *, workspace_id: UUID, evidence_id: UUID
) -> EvidenceRecord:
    """Retrieve a workspace-scoped evidence record or raise 404."""
    record = await _repo.get_in_workspace(db, workspace_id=workspace_id, evidence_id=evidence_id)
    if record is None:
        raise AppException(
            "Evidence record not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="evidence_not_found",
        )
    return record


async def list_evidence(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    source_id: UUID | None = None,
    evidence_type: EvidenceType | None = None,
    entity_type: EvidenceEntityType | None = None,
    entity_id: UUID | None = None,
    validation_status: EvidenceValidationStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[EvidenceRecord], int]:
    """List workspace-scoped evidence records with optional provenance filters."""
    return await _repo.list_in_workspace(
        db,
        workspace_id=workspace_id,
        source_id=source_id,
        evidence_type=evidence_type,
        entity_type=entity_type,
        entity_id=entity_id,
        validation_status=validation_status,
        limit=limit,
        offset=offset,
    )
