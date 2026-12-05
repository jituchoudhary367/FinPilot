"""Workspace-scoped financial data processing run and stage ORM models."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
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


class DataProcessingRun(Base):
    """Idempotent workspace-scoped execution record for the financial processing pipeline."""

    __tablename__ = "data_processing_runs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_data_processing_runs_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "idempotency_key",
            name="uq_data_processing_runs_ws_idempotency",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "raw_record_id"],
            ["raw_data_records.workspace_id", "raw_data_records.id"],
            name="fk_data_processing_runs_ws_raw",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "domain IN ('sec_financials', 'financial_statements', 'market_data', 'economic_data')",
            name="valid_domain",
        ),
        CheckConstraint(
            "status IN ('received', 'stored', 'extracting', 'extracted', "
            "'normalizing', 'normalized', 'validating', 'validated', "
            "'requires_review', 'failed')",
            name="valid_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    processing_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="1.0.0", server_default=text("'1.0.0'")
    )
    domain: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        default="received",
        server_default=text("'received'"),
    )
    raw_record_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    gateway_execution_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("mcp_executions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    agent_identity: Mapped[str] = mapped_column(String(120), nullable=False)
    request_parameters: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    summary: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=func.now(),
    )


class DataProcessingStage(Base):
    """Per-stage execution trace and inspectable output for a processing run."""

    __tablename__ = "data_processing_stages"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "run_id", "stage_name", name="uq_data_processing_stages_ws_run_stage"
        ),
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["data_processing_runs.workspace_id", "data_processing_runs.id"],
            name="fk_data_processing_stages_ws_run",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'skipped')",
            name="valid_stage_status",
        ),
        CheckConstraint("stage_order >= 1", name="positive_stage_order"),
        CheckConstraint(
            "records_in >= 0 AND records_out >= 0 AND records_failed >= 0",
            name="non_negative_counts",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    run_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    stage_name: Mapped[str] = mapped_column(String(64), nullable=False)
    stage_order: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending", server_default=text("'pending'")
    )
    records_in: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    records_out: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    records_failed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    stage_output: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    error_details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
