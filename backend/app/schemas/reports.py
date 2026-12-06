"""Pydantic v2 request and response schemas for Reports, Exports, Sharing, & Iteration."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.reports.contracts import (
    EvidenceAppendixItem,
    GeneratedReportDocument,
    KeyFindingItem,
)


class ResearchRunUpdateRequest(BaseModel):
    """Rename or archive a workspace research run cleanly."""

    title: str | None = Field(default=None, min_length=2, max_length=200)
    is_archived: bool | None = None


class ResearchRunRerunRequest(BaseModel):
    """Iterate or retry a research run while preserving parent history."""

    title: str | None = Field(default=None, min_length=2, max_length=200)
    query: str | None = Field(default=None, min_length=3, max_length=4000)
    tickers: list[str] | None = Field(default=None, max_length=20)
    parameters: dict[str, Any] | None = None
    reason: str = Field(default="Analyst requested updated iteration", max_length=500)
    execute_immediately: bool = True


class ResearchStatusSummaryResponse(BaseModel):
    """Lightweight workflow and agent task status snapshot for controlled UI polling."""

    run_id: UUID
    workspace_id: UUID
    title: str | None = None
    status: str
    research_category: str
    is_terminal: bool
    completed_steps: int = 0
    failed_steps: int = 0
    skipped_steps: int = 0
    total_steps: int = 0
    error_category: str | None = None
    error_message: str | None = None
    qa_status: str | None = None
    tasks: list[dict[str, Any]] = Field(default_factory=list)
    updated_at: datetime


class ReportGenerateRequest(BaseModel):
    """Request to assemble & persist a versioned structured research report."""

    research_id: UUID
    title: str | None = Field(default=None, min_length=2, max_length=240)
    idempotency_key: str | None = Field(default=None, min_length=4, max_length=160)
    force_new_version: bool = False


class ReportVersionSummaryResponse(BaseModel):
    """Metadata summary for one immutable report version."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    report_id: UUID
    research_id: UUID
    qa_report_id: UUID | None = None
    version_number: int
    generation_mode: str
    title: str
    section_metadata: dict[str, Any]
    agent_versions: dict[str, Any]
    evidence_ids: list[str]
    calculation_ids: list[str]
    content_hash: str
    created_by: UUID
    created_at: datetime


class ReportSummaryResponse(BaseModel):
    """Top-level report card response for listings and workspace dashboard."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    research_id: UUID
    workflow_execution_id: UUID | None = None
    qa_report_id: UUID | None = None
    parent_report_id: UUID | None = None
    title: str
    research_category: str
    entity_label: str | None = None
    latest_version: int
    qa_status_snapshot: str | None = None
    is_approved_for_export: bool
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class ReportDetailResponse(ReportSummaryResponse):
    """Complete inspectable Research Report including current structured version payload."""

    active_version: ReportVersionSummaryResponse
    document: GeneratedReportDocument


class ReportExportRequest(BaseModel):
    """Request to render and audit an export file in PDF, Markdown, or CSV."""

    export_format: Literal["pdf", "markdown", "csv"]
    version_number: int | None = Field(default=None, ge=1)
    dataset_key: str | None = Field(default=None, max_length=64)
    allow_failed_diagnostic: bool = False


class ReportExportRecordResponse(BaseModel):
    """Auditable export log record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    report_id: UUID
    report_version: int
    export_format: str
    dataset_key: str | None = None
    status: str
    file_name: str
    mime_type: str
    byte_size: int
    checksum_sha256: str
    error_message: str | None = None
    exported_by_user_id: UUID
    created_at: datetime


class ReportShareCreateRequest(BaseModel):
    """Share a workspace report with another active member of the same workspace."""

    shared_with_user_id: UUID
    access_level: Literal["view", "comment"] = "view"
    note: str | None = Field(default=None, max_length=500)


class ReportShareResponse(BaseModel):
    """Serialized workspace-scoped sharing grant."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    report_id: UUID
    shared_with_user_id: UUID
    shared_by_user_id: UUID
    access_level: str
    note: str | None = None
    is_revoked: bool
    revoked_by_user_id: UUID | None = None
    revoked_at: datetime | None = None
    created_at: datetime


class FindingEvidenceDetailResponse(BaseModel):
    """Complete evidence & provenance inspection payload for a specific finding."""

    finding: KeyFindingItem
    evidence_items: list[EvidenceAppendixItem]
    calculation_ids: list[str]
