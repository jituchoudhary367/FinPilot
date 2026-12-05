"""Workspace-scoped end-to-end processing and calculation lineage ORM model."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DataLineageLink(Base):
    """Connects validated financial observations and calculations back to raw MCP evidence."""

    __tablename__ = "data_lineage_links"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["data_processing_runs.workspace_id", "data_processing_runs.id"],
            name="fk_data_lineage_links_ws_run",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_data_lineage_links_ws_evidence",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "raw_record_id"],
            ["raw_data_records.workspace_id", "raw_data_records.id"],
            name="fk_data_lineage_links_ws_raw",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "validation_result_id"],
            ["validation_results.workspace_id", "validation_results.id"],
            name="fk_data_lineage_links_ws_validation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "reconciliation_id"],
            ["reconciliation_records.workspace_id", "reconciliation_records.id"],
            name="fk_data_lineage_links_ws_reconciliation",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "calculation_id"],
            ["calculation_records.workspace_id", "calculation_records.id"],
            name="fk_data_lineage_links_ws_calculation",
            ondelete="RESTRICT",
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
    entity_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    evidence_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    raw_record_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    gateway_execution_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("mcp_executions.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    validation_result_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    reconciliation_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    calculation_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), index=True, nullable=True
    )
    parent_entity_type: Mapped[str | None] = mapped_column(String(48), nullable=True)
    parent_entity_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    transformations: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    lineage_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="1.0.0", server_default=text("'1.0.0'")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
