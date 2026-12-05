"""Workspace-scoped financial reconciliation decision ORM model."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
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


class ReconciliationRecord(Base):
    """Audit record comparing competing financial observations and documenting conflicts."""

    __tablename__ = "reconciliation_records"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_reconciliation_records_ws_id"),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["data_processing_runs.workspace_id", "data_processing_runs.id"],
            name="fk_reconciliation_records_ws_run",
            ondelete="SET NULL",
        ),
        CheckConstraint(
            "conflict_status IN ('no_conflict', 'resolved', 'restated', "
            "'unresolved_conflict', 'incompatible_comparison')",
            name="valid_conflict_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=True)
    entity_type: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    subject_key: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    metric_code: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    period_key: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    compared_observation_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    selected_observation_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), nullable=True
    )
    comparison_criteria: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    conflict_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    rule_version: Mapped[str] = mapped_column(String(32), nullable=False)
    reconciled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
