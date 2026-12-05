"""Workspace-scoped evidence and provenance repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reference_data import EvidenceEntityType, EvidenceType, EvidenceValidationStatus
from app.models.evidence import EvidenceRecord
from app.repositories.base import apply_exact_filters, paginate_scalars


class EvidenceRepository:
    """Persistence operations for workspace-scoped evidence records."""

    async def get_in_workspace(
        self, db: AsyncSession, *, workspace_id: UUID, evidence_id: UUID
    ) -> EvidenceRecord | None:
        return await db.scalar(
            select(EvidenceRecord).where(
                EvidenceRecord.workspace_id == workspace_id,
                EvidenceRecord.id == evidence_id,
            )
        )

    async def list_in_workspace(
        self,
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
        stmt = (
            select(EvidenceRecord)
            .where(EvidenceRecord.workspace_id == workspace_id)
            .order_by(EvidenceRecord.retrieval_timestamp.desc())
        )
        stmt = apply_exact_filters(
            stmt,
            [
                EvidenceRecord.source_id == source_id if source_id else None,
                EvidenceRecord.evidence_type == evidence_type.value if evidence_type else None,
                EvidenceRecord.entity_type == entity_type.value if entity_type else None,
                EvidenceRecord.entity_id == entity_id if entity_id else None,
                (
                    EvidenceRecord.validation_status == validation_status.value
                    if validation_status
                    else None
                ),
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create(self, db: AsyncSession, record: EvidenceRecord) -> EvidenceRecord:
        db.add(record)
        await db.flush()
        return record
