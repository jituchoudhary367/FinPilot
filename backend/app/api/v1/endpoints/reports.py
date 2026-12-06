"""Workspace-scoped API endpoints for Research Reports, Findings, Exports, & Sharing."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.errors import AppException
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.repositories.quality_repository import QualityRepository
from app.repositories.reports_repository import ReportsRepository
from app.schemas.common import PaginatedResponse
from app.schemas.quality import ResearchQAReportResponse
from app.schemas.reports import (
    FindingEvidenceDetailResponse,
    ReportDetailResponse,
    ReportExportRecordResponse,
    ReportExportRequest,
    ReportGenerateRequest,
    ReportShareCreateRequest,
    ReportShareResponse,
    ReportSummaryResponse,
    ReportVersionSummaryResponse,
)
from app.services.quality_service import build_qa_report_response
from app.services.report_service import (
    export_report_artifact,
    find_finding_with_evidence,
    generate_or_get_report,
    get_report_detail_by_id,
    revoke_report_share_in_workspace,
    share_report_in_workspace,
)

reports_router = APIRouter(tags=["Research Reports, Export & Sharing"])


@reports_router.post(
    "/reports/generate",
    response_model=ReportDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_report(
    request: Request,
    payload: ReportGenerateRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_GENERATE)
    ),
) -> ReportDetailResponse:
    """Assemble and persist a structured versioned Research Report from validated outputs."""
    return await generate_or_get_report(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )


@reports_router.get(
    "/reports",
    response_model=PaginatedResponse[ReportSummaryResponse],
)
async def list_reports(
    research_id: UUID | None = Query(default=None),
    research_category: str | None = Query(default=None),
    qa_status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_READ)
    ),
) -> PaginatedResponse[ReportSummaryResponse]:
    """List workspace research reports with category, QA status, search, & date filters."""
    rows, total = await ReportsRepository.list_reports(
        db,
        workspace_id=context.workspace.id,
        research_id=research_id,
        research_category=research_category,
        qa_status=qa_status,
        search=search,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[ReportSummaryResponse.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@reports_router.get(
    "/reports/{report_id}",
    response_model=ReportDetailResponse,
)
async def get_report_detail(
    report_id: UUID,
    version: int | None = Query(default=None, ge=1),
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_READ)
    ),
) -> ReportDetailResponse:
    """Retrieve a structured Research Report and requested (or latest) version."""
    return await get_report_detail_by_id(
        db,
        workspace_id=context.workspace.id,
        report_id=report_id,
        version_number=version,
    )


@reports_router.get(
    "/reports/{report_id}/versions",
    response_model=PaginatedResponse[ReportVersionSummaryResponse],
)
async def list_report_versions(
    report_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_READ)
    ),
) -> PaginatedResponse[ReportVersionSummaryResponse]:
    """List all immutable versions preserved for a workspace Research Report."""
    report = await ReportsRepository.get_report(
        db, workspace_id=context.workspace.id, report_id=report_id
    )
    if report is None:
        raise AppException("Research report not found", status_code=404, code="report_not_found")
    versions = await ReportsRepository.list_versions(
        db, workspace_id=context.workspace.id, report_id=report.id
    )
    return PaginatedResponse(
        items=[ReportVersionSummaryResponse.model_validate(v) for v in versions],
        total=len(versions),
        limit=100,
        offset=0,
    )


@reports_router.post(
    "/reports/{report_id}/export",
)
async def export_report(
    request: Request,
    report_id: UUID,
    payload: ReportExportRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_EXPORT)
    ),
) -> Response:
    """Export a report as PDF, Markdown, or CSV while enforcing QA/RBAC security rules."""
    rendered, filename, mime_type, export_rec = await export_report_artifact(
        db,
        workspace_id=context.workspace.id,
        user_id=context.user.id,
        report_id=report_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return Response(
        content=rendered,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Export-ID": str(export_rec.id),
            "X-Export-Checksum-SHA256": export_rec.checksum_sha256,
        },
    )


@reports_router.get(
    "/reports/{report_id}/exports",
    response_model=PaginatedResponse[ReportExportRecordResponse],
)
async def list_report_exports(
    report_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_READ)
    ),
) -> PaginatedResponse[ReportExportRecordResponse]:
    """List export audit history for a workspace Research Report."""
    report = await ReportsRepository.get_report(
        db, workspace_id=context.workspace.id, report_id=report_id
    )
    if report is None:
        raise AppException("Research report not found", status_code=404, code="report_not_found")
    rows = await ReportsRepository.list_exports(
        db, workspace_id=context.workspace.id, report_id=report.id
    )
    return PaginatedResponse(
        items=[ReportExportRecordResponse.model_validate(r) for r in rows],
        total=len(rows),
        limit=100,
        offset=0,
    )


@reports_router.post(
    "/reports/{report_id}/share",
    response_model=ReportShareResponse,
    status_code=status.HTTP_201_CREATED,
)
async def share_report(
    request: Request,
    report_id: UUID,
    payload: ReportShareCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_SHARE)
    ),
) -> ReportShareResponse:
    """Share a report securely with an active member of the same workspace."""
    row = await share_report_in_workspace(
        db,
        workspace_id=context.workspace.id,
        actor_user_id=context.user.id,
        report_id=report_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return ReportShareResponse.model_validate(row)


@reports_router.get(
    "/reports/{report_id}/shares",
    response_model=PaginatedResponse[ReportShareResponse],
)
async def list_report_shares(
    report_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_READ)
    ),
) -> PaginatedResponse[ReportShareResponse]:
    """List workspace-scoped shares granted on a report."""
    report = await ReportsRepository.get_report(
        db, workspace_id=context.workspace.id, report_id=report_id
    )
    if report is None:
        raise AppException("Research report not found", status_code=404, code="report_not_found")
    rows = await ReportsRepository.list_shares(
        db, workspace_id=context.workspace.id, report_id=report.id
    )
    return PaginatedResponse(
        items=[ReportShareResponse.model_validate(r) for r in rows],
        total=len(rows),
        limit=100,
        offset=0,
    )


@reports_router.delete(
    "/reports/{report_id}/share/{share_id}",
    response_model=ReportShareResponse,
)
async def revoke_report_share(
    request: Request,
    report_id: UUID,
    share_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_SHARE)
    ),
) -> ReportShareResponse:
    """Revoke a previously granted workspace report share."""
    row = await revoke_report_share_in_workspace(
        db,
        workspace_id=context.workspace.id,
        actor_user_id=context.user.id,
        report_id=report_id,
        share_id=share_id,
        request_id=getattr(request.state, "request_id", None),
    )
    return ReportShareResponse.model_validate(row)


@reports_router.get(
    "/reports/{report_id}/findings",
)
async def list_report_findings(
    report_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_READ)
    ),
) -> dict[str, object]:
    """Return structured findings embedded in the active report version."""
    detail = await get_report_detail_by_id(
        db, workspace_id=context.workspace.id, report_id=report_id
    )
    return {
        "report_id": str(detail.id),
        "version_number": detail.active_version.version_number,
        "items": [f.model_dump(mode="json") for f in detail.document.key_findings],
        "total": len(detail.document.key_findings),
    }


@reports_router.get(
    "/reports/{report_id}/qa",
    response_model=ResearchQAReportResponse,
)
async def get_report_qa(
    report_id: UUID,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.REPORT_READ)
    ),
) -> ResearchQAReportResponse:
    """Inspect the Phase 8 Research QA report linked to a Research Report."""
    report = await ReportsRepository.get_report(
        db, workspace_id=context.workspace.id, report_id=report_id
    )
    if report is None:
        raise AppException("Research report not found", status_code=404, code="report_not_found")
    qa_row = await QualityRepository.get_latest_qa_report(
        db, workspace_id=context.workspace.id, research_id=report.research_id
    )
    if qa_row is None:
        raise AppException("QA report not found for report", status_code=404, code="qa_not_found")
    return await build_qa_report_response(db, workspace_id=context.workspace.id, qa_row=qa_row)


@reports_router.get(
    "/findings/{finding_id}",
    response_model=FindingEvidenceDetailResponse,
)
async def get_finding_detail(
    finding_id: str,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> FindingEvidenceDetailResponse:
    """Retrieve a finding and its linked workspace evidence and calculations."""
    return await find_finding_with_evidence(
        db, workspace_id=context.workspace.id, finding_id=finding_id
    )


@reports_router.get(
    "/findings/{finding_id}/evidence",
    response_model=FindingEvidenceDetailResponse,
)
async def get_finding_evidence(
    finding_id: str,
    db: AsyncSession = Depends(get_db_session),
    context: WorkspaceContext = Depends(
        require_header_workspace_permission(Permission.RESEARCH_READ)
    ),
) -> FindingEvidenceDetailResponse:
    """Retrieve supporting evidence and calculation provenance for a specific finding."""
    return await find_finding_with_evidence(
        db, workspace_id=context.workspace.id, finding_id=finding_id
    )
