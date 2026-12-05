"""Workspace-scoped evidence and provenance registry ORM model."""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EvidenceRecord(Base):
    """Provenance record linking workspace observations to source artifacts."""

    __tablename__ = "evidence_records"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_evidence_records_ws_id"),
        CheckConstraint(
            "evidence_type IN ('regulatory_filing', 'financial_statement', "
            "'market_observation', 'economic_observation', 'company_disclosure', "
            "'news_article', 'other')",
            name="valid_evidence_type",
        ),
        CheckConstraint(
            "entity_type IN ('company', 'security', 'financial_statement', "
            "'financial_metric', 'market_data', 'economic_indicator', 'portfolio', 'other')",
            name="valid_entity_type",
        ),
        CheckConstraint(
            "validation_status IN ('unverified', 'retrieved', 'validated')",
            name="valid_validation_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    evidence_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    entity_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    title: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    retrieval_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    content_reference: Mapped[str | None] = mapped_column(String(512), nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    validation_status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="retrieved",
        server_default=text("'retrieved'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
