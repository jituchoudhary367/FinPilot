"""Workspace-scoped ORM models for structured Research Reports, Versions, Exports, & Shares."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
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


class ResearchReport(Base):
    """Top-level workspace-scoped Research Report envelope linked cleanly to a ResearchRun."""

    __tablename__ = "research_reports"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_research_reports_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "idempotency_key",
            name="uq_research_reports_ws_idempotency",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_research_reports_ws_research",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "workflow_execution_id"],
            ["workflow_executions.workspace_id", "workflow_executions.id"],
            name="fk_research_reports_ws_execution",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "qa_report_id"],
            ["research_qa_reports.workspace_id", "research_qa_reports.id"],
            name="fk_research_reports_ws_qa",
            ondelete="SET NULL",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "parent_report_id"],
            ["research_reports.workspace_id", "research_reports.id"],
            name="fk_research_reports_ws_parent",
            ondelete="SET NULL",
        ),
        Index("ix_research_reports_ws_research", "workspace_id", "research_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    research_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    workflow_execution_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    qa_report_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    parent_report_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    research_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    latest_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    qa_status_snapshot: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    is_approved_for_export: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    idempotency_key: Mapped[str | None] = mapped_column(String(160), nullable=True)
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
        index=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=lambda: datetime.now(tz=UTC),
    )


class ResearchReportVersion(Base):
    """Immutable versioned snapshot of a structured FinPilot Research Report."""

    __tablename__ = "research_report_versions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_report_versions_ws_id"),
        UniqueConstraint(
            "workspace_id",
            "report_id",
            "version_number",
            name="uq_report_versions_ws_report_ver",
        ),
        CheckConstraint(
            "generation_mode IN ('standard', 'diagnostic_draft')",
            name="ck_report_versions_valid_mode",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "report_id"],
            ["research_reports.workspace_id", "research_reports.id"],
            name="fk_report_versions_ws_report",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "research_id"],
            ["research_runs.workspace_id", "research_runs.id"],
            name="fk_report_versions_ws_research",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    research_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    qa_report_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    generation_mode: Mapped[str] = mapped_column(
        String(32), nullable=False, default="standard", server_default=text("'standard'")
    )
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    report_payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    section_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    agent_versions: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    evidence_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    calculation_ids: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        index=True,
    )


class ReportExportRecord(Base):
    """Append-only workspace audit record of PDF, Markdown, and CSV report exports."""

    __tablename__ = "report_exports"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_report_exports_ws_id"),
        CheckConstraint(
            "export_format IN ('pdf', 'markdown', 'csv')",
            name="ck_report_exports_valid_format",
        ),
        CheckConstraint(
            "status IN ('completed', 'failed', 'blocked')",
            name="ck_report_exports_valid_status",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "report_id"],
            ["research_reports.workspace_id", "research_reports.id"],
            name="fk_report_exports_ws_report",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    report_version: Mapped[int] = mapped_column(Integer, nullable=False)
    export_format: Mapped[str] = mapped_column(String(24), nullable=False)
    dataset_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    exported_by_user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        index=True,
    )


class ReportShareRecord(Base):
    """Workspace-scoped report sharing grant with explicit revocation and audit trail."""

    __tablename__ = "report_shares"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_report_shares_ws_id"),
        CheckConstraint(
            "access_level IN ('view', 'comment')",
            name="ck_report_shares_valid_access",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "report_id"],
            ["research_reports.workspace_id", "research_reports.id"],
            name="fk_report_shares_ws_report",
            ondelete="CASCADE",
        ),
        Index("ix_report_shares_ws_report", "workspace_id", "report_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    report_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    shared_with_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    shared_by_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    access_level: Mapped[str] = mapped_column(
        String(24), nullable=False, default="view", server_default=text("'view'")
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_revoked: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false"), index=True
    )
    revoked_by_user_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        index=True,
    )
