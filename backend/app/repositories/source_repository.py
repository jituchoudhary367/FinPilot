"""Global source registry and workspace ingestion metadata repositories."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reference_data import IngestionDataType, IngestionStatus, SourceType, TrustTier
from app.models.ingestion_record import IngestionRecord
from app.models.source import Source
from app.repositories.base import apply_exact_filters, paginate_scalars


class SourceRepository:
    """Persistence operations for the global source registry."""

    async def get_by_id(self, db: AsyncSession, source_id: UUID) -> Source | None:
        return await db.scalar(select(Source).where(Source.id == source_id))

    async def get_by_provider_code(self, db: AsyncSession, provider_code: str) -> Source | None:
        return await db.scalar(select(Source).where(Source.provider_code == provider_code))

    async def list_sources(
        self,
        db: AsyncSession,
        *,
        trust_tier: TrustTier | None = None,
        source_type: SourceType | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Source], int]:
        stmt = select(Source).order_by(Source.trust_tier.asc(), Source.name.asc())
        stmt = apply_exact_filters(
            stmt,
            [
                Source.trust_tier == trust_tier.value if trust_tier else None,
                Source.source_type == source_type.value if source_type else None,
                Source.is_active.is_(is_active) if is_active is not None else None,
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create(self, db: AsyncSession, source: Source) -> Source:
        db.add(source)
        await db.flush()
        return source


class IngestionRepository:
    """Persistence operations for workspace-scoped ingestion metadata."""

    async def get_in_workspace(
        self, db: AsyncSession, *, workspace_id: UUID, ingestion_id: UUID
    ) -> IngestionRecord | None:
        return await db.scalar(
            select(IngestionRecord).where(
                IngestionRecord.workspace_id == workspace_id,
                IngestionRecord.id == ingestion_id,
            )
        )

    async def list_in_workspace(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        source_id: UUID | None = None,
        data_type: IngestionDataType | None = None,
        status: IngestionStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[IngestionRecord], int]:
        stmt = (
            select(IngestionRecord)
            .where(IngestionRecord.workspace_id == workspace_id)
            .order_by(IngestionRecord.created_at.desc())
        )
        stmt = apply_exact_filters(
            stmt,
            [
                IngestionRecord.source_id == source_id if source_id else None,
                IngestionRecord.data_type == data_type.value if data_type else None,
                IngestionRecord.status == status.value if status else None,
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create(self, db: AsyncSession, record: IngestionRecord) -> IngestionRecord:
        db.add(record)
        await db.flush()
        return record
