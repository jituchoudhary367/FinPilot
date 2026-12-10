"""Application service coordinating Report generation, versioning, export, & sharing."""

import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppException
from app.core.quality_types import QAStatus
from app.models.reports import (
    ReportExportRecord,
    ReportShareRecord,
    ResearchReport,
    ResearchReportVersion,
)
from app.observability.metrics import REPORT_EXPORTS_TOTAL
from app.reports.contracts import GeneratedReportDocument
from app.reports.exporter import (
    SUPPORTED_CSV_DATASETS,
    compute_sha256,
    render_dataset_csv,
    render_report_markdown,
    render_report_pdf,
    sanitize_filename,
)
from app.reports.generator import build_report_from_research
from app.repositories.orchestration_repository import OrchestrationRepository
from app.repositories.quality_repository import QualityRepository
from app.repositories.reports_repository import ReportsRepository
from app.schemas.reports import (
    FindingEvidenceDetailResponse,
    ReportDetailResponse,
    ReportExportRequest,
    ReportGenerateRequest,
    ReportShareCreateRequest,
    ReportVersionSummaryResponse,
)
from app.services.audit import add_audit_event


def _assemble_report_detail(
    report_row: ResearchReport,
    ver_row: ResearchReportVersion,
) -> ReportDetailResponse:
    doc = GeneratedReportDocument.model_validate(ver_row.report_payload)
    ver_summary = ReportVersionSummaryResponse.model_validate(ver_row)
    return ReportDetailResponse(
        id=report_row.id,
        workspace_id=report_row.workspace_id,
        research_id=report_row.research_id,
        workflow_execution_id=report_row.workflow_execution_id,
        qa_report_id=report_row.qa_report_id,
        parent_report_id=report_row.parent_report_id,
        title=ver_row.title,
        research_category=report_row.research_category,
        entity_label=report_row.entity_label,
        latest_version=report_row.latest_version,
        qa_status_snapshot=report_row.qa_status_snapshot,
        is_approved_for_export=report_row.is_approved_for_export,
        created_by=report_row.created_by,
        created_at=report_row.created_at,
        updated_at=report_row.updated_at,
        active_version=ver_summary,
        document=doc,
    )


async def generate_or_get_report(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    payload: ReportGenerateRequest,
    request_id: str | None = None,
) -> ReportDetailResponse:
    """Assemble and persist a versioned structured report cleanly & idempotently."""
    if payload.idempotency_key:
        existing_idem = await ReportsRepository.get_by_idempotency(
            db, workspace_id=workspace_id, idempotency_key=payload.idempotency_key
        )
        if existing_idem is not None:
            ver = await ReportsRepository.get_version(
                db, workspace_id=workspace_id, report_id=existing_idem.id
            )
            if ver is not None:
                return _assemble_report_detail(existing_idem, ver)

    run = await OrchestrationRepository.get_run(
        db, workspace_id=workspace_id, run_id=payload.research_id
    )
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")

    execution = await OrchestrationRepository.get_latest_execution(
        db, workspace_id=workspace_id, run_id=run.id
    )
    outputs = await OrchestrationRepository.list_outputs(
        db, workspace_id=workspace_id, run_id=run.id
    )
    qa_row = await QualityRepository.get_latest_qa_report(
        db, workspace_id=workspace_id, research_id=run.id
    )

    existing_report = await ReportsRepository.get_by_research(
        db, workspace_id=workspace_id, research_id=run.id
    )
    if existing_report is not None and not payload.force_new_version:
        # Idempotent reuse when QA version & title match latest persisted version.
        latest_ver = await ReportsRepository.get_version(
            db,
            workspace_id=workspace_id,
            report_id=existing_report.id,
            version_number=existing_report.latest_version,
        )
        qa_id = qa_row.id if qa_row else None
        if (
            latest_ver is not None
            and latest_ver.qa_report_id == qa_id
            and (not payload.title or payload.title == latest_ver.title)
        ):
            return _assemble_report_detail(existing_report, latest_ver)

    doc, sec_meta, agent_versions, ev_ids, calc_ids = await build_report_from_research(
        db,
        workspace_id=workspace_id,
        run=run,
        execution=execution,
        outputs=outputs,
        qa_report=qa_row,
        title_override=payload.title,
    )
    payload_dict = doc.model_dump(mode="json")
    content_hash = compute_sha256(
        json.dumps(payload_dict, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )

    parent_report_id: UUID | None = None
    if run.parent_run_id is not None:
        parent_rep = await ReportsRepository.get_by_research(
            db, workspace_id=workspace_id, research_id=run.parent_run_id
        )
        if parent_rep is not None:
            parent_report_id = parent_rep.id

    if existing_report is None:
        report_row = ResearchReport(
            id=uuid4(),
            workspace_id=workspace_id,
            research_id=run.id,
            workflow_execution_id=execution.id if execution else None,
            qa_report_id=qa_row.id if qa_row else None,
            parent_report_id=parent_report_id,
            title=doc.cover.title,
            research_category=run.research_category,
            entity_label=doc.cover.entity,
            latest_version=1,
            qa_status_snapshot=doc.cover.qa_status,
            is_approved_for_export=doc.cover.is_approved_for_export,
            idempotency_key=payload.idempotency_key,
            created_by=user_id,
        )
        db.add(report_row)
        await db.flush()
        ver_num = 1
    else:
        report_row = existing_report
        ver_num = report_row.latest_version + 1
        report_row.latest_version = ver_num
        report_row.qa_report_id = qa_row.id if qa_row else None
        report_row.qa_status_snapshot = doc.cover.qa_status
        report_row.is_approved_for_export = doc.cover.is_approved_for_export
        report_row.title = doc.cover.title
        report_row.updated_at = datetime.now(tz=UTC)

    ver_row = ResearchReportVersion(
        id=uuid4(),
        workspace_id=workspace_id,
        report_id=report_row.id,
        research_id=run.id,
        qa_report_id=qa_row.id if qa_row else None,
        version_number=ver_num,
        generation_mode=doc.cover.generation_mode,
        title=doc.cover.title,
        report_payload=payload_dict,
        section_metadata=sec_meta,
        agent_versions=agent_versions,
        evidence_ids=ev_ids,
        calculation_ids=calc_ids,
        content_hash=content_hash,
        created_by=user_id,
    )
    db.add(ver_row)
    add_audit_event(
        db,
        action="report.generated",
        outcome="success",
        workspace_id=workspace_id,
        actor_user_id=user_id,
        resource_type="research_report",
        resource_id=str(report_row.id),
        request_id=request_id,
        metadata={
            "research_id": str(run.id),
            "version_number": ver_num,
            "generation_mode": doc.cover.generation_mode,
            "qa_status": doc.cover.qa_status,
        },
    )
    await db.commit()
    return _assemble_report_detail(report_row, ver_row)


async def get_report_detail_by_id(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    report_id: UUID,
    version_number: int | None = None,
) -> ReportDetailResponse:
    """Fetch a workspace-scoped Research Report & requested immutable version."""
    report_row = await ReportsRepository.get_report(
        db, workspace_id=workspace_id, report_id=report_id
    )
    if report_row is None:
        raise AppException("Research report not found", status_code=404, code="report_not_found")
    ver_row = await ReportsRepository.get_version(
        db,
        workspace_id=workspace_id,
        report_id=report_row.id,
        version_number=version_number,
    )
    if ver_row is None:
        raise AppException(
            "Requested report version not found", status_code=404, code="report_version_not_found"
        )
    return _assemble_report_detail(report_row, ver_row)


async def export_report_artifact(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    report_id: UUID,
    payload: ReportExportRequest,
    request_id: str | None = None,
) -> tuple[bytes, str, str, ReportExportRecord]:
    """Enforce QA/RBAC rules, render PDF/Markdown/CSV bytes, and persist audit trail."""
    report_row = await ReportsRepository.get_report(
        db, workspace_id=workspace_id, report_id=report_id
    )
    if report_row is None:
        raise AppException("Research report not found", status_code=404, code="report_not_found")

    ver_row = await ReportsRepository.get_version(
        db,
        workspace_id=workspace_id,
        report_id=report_row.id,
        version_number=payload.version_number,
    )
    if ver_row is None:
        raise AppException(
            "Requested report version not found", status_code=404, code="report_version_not_found"
        )

    doc = GeneratedReportDocument.model_validate(ver_row.report_payload)
    is_failed_qa = doc.research_qa.qa_status == str(QAStatus.FAILED)

    if is_failed_qa and not payload.allow_failed_diagnostic:
        blocked_rec = ReportExportRecord(
            id=uuid4(),
            workspace_id=workspace_id,
            report_id=report_row.id,
            report_version=ver_row.version_number,
            export_format=payload.export_format,
            dataset_key=payload.dataset_key,
            status="blocked",
            file_name=sanitize_filename(ver_row.title, suffix=payload.export_format),
            mime_type="application/octet-stream",
            byte_size=0,
            checksum_sha256="0" * 64,
            error_message="Export blocked because Research QA failed blocking quality gates.",
            exported_by_user_id=user_id,
        )
        db.add(blocked_rec)
        add_audit_event(
            db,
            action="report.export_blocked_failed_qa",
            outcome="denied",
            workspace_id=workspace_id,
            actor_user_id=user_id,
            resource_type="research_report",
            resource_id=str(report_row.id),
            request_id=request_id,
            metadata={"qa_status": doc.research_qa.qa_status, "format": payload.export_format},
        )
        await db.commit()
        REPORT_EXPORTS_TOTAL.labels(export_format=payload.export_format, status="blocked").inc()
        raise AppException(
            "Report failed Research QA gates; pass allow_failed_diagnostic=true to export "
            "clearly labeled diagnostic draft.",
            status_code=422,
            code="report_qa_failed_export_blocked",
        )

    if payload.export_format == "csv":
        ds_key = payload.dataset_key or "findings"
        if ds_key not in SUPPORTED_CSV_DATASETS:
            raise AppException(
                f"Unsupported CSV dataset_key {ds_key!r}. Supported: "
                + ", ".join(sorted(SUPPORTED_CSV_DATASETS)),
                status_code=422,
                code="invalid_csv_dataset",
            )
        rendered = render_dataset_csv(doc, dataset_key=ds_key)
        mime = "text/csv; charset=utf-8"
        filename = sanitize_filename(
            f"{ver_row.title}_{ds_key}_v{ver_row.version_number}", suffix="csv"
        )
    elif payload.export_format == "markdown":
        rendered = render_report_markdown(doc, report_version=ver_row.version_number)
        mime = "text/markdown; charset=utf-8"
        filename = sanitize_filename(f"{ver_row.title}_v{ver_row.version_number}", suffix="md")
    else:
        rendered = render_report_pdf(doc, report_version=ver_row.version_number)
        mime = "application/pdf"
        filename = sanitize_filename(f"{ver_row.title}_v{ver_row.version_number}", suffix="pdf")

    settings = get_settings()
    if len(rendered) > settings.MAX_EXPORT_BYTES:
        REPORT_EXPORTS_TOTAL.labels(export_format=payload.export_format, status="rejected").inc()
        raise AppException(
            f"Export artifact ({len(rendered)} bytes) exceeds MAX_EXPORT_BYTES limit.",
            status_code=413,
            code="report_export_size_exceeded",
        )

    digest = compute_sha256(rendered)
    REPORT_EXPORTS_TOTAL.labels(export_format=payload.export_format, status="completed").inc()
    export_rec = ReportExportRecord(
        id=uuid4(),
        workspace_id=workspace_id,
        report_id=report_row.id,
        report_version=ver_row.version_number,
        export_format=payload.export_format,
        dataset_key=payload.dataset_key if payload.export_format == "csv" else None,
        status="completed",
        file_name=filename,
        mime_type=mime,
        byte_size=len(rendered),
        checksum_sha256=digest,
        exported_by_user_id=user_id,
    )
    db.add(export_rec)
    add_audit_event(
        db,
        action="report.exported",
        outcome="success",
        workspace_id=workspace_id,
        actor_user_id=user_id,
        resource_type="research_report",
        resource_id=str(report_row.id),
        request_id=request_id,
        metadata={
            "export_id": str(export_rec.id),
            "format": payload.export_format,
            "dataset_key": export_rec.dataset_key,
            "byte_size": len(rendered),
            "qa_status": doc.research_qa.qa_status,
        },
    )
    await db.commit()
    return rendered, filename, mime, export_rec


async def share_report_in_workspace(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    report_id: UUID,
    payload: ReportShareCreateRequest,
    request_id: str | None = None,
) -> ReportShareRecord:
    """Share a report strictly with another active member of the same workspace."""
    report_row = await ReportsRepository.get_report(
        db, workspace_id=workspace_id, report_id=report_id
    )
    if report_row is None:
        raise AppException("Research report not found", status_code=404, code="report_not_found")

    is_member = await ReportsRepository.is_active_workspace_member(
        db, workspace_id=workspace_id, user_id=payload.shared_with_user_id
    )
    if not is_member:
        raise AppException(
            "Target user is not an active member of this workspace",
            status_code=403,
            code="target_user_not_workspace_member",
        )

    share_row = ReportShareRecord(
        id=uuid4(),
        workspace_id=workspace_id,
        report_id=report_row.id,
        shared_with_user_id=payload.shared_with_user_id,
        shared_by_user_id=actor_user_id,
        access_level=payload.access_level,
        note=payload.note,
    )
    db.add(share_row)
    add_audit_event(
        db,
        action="report.shared",
        outcome="success",
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        resource_type="research_report",
        resource_id=str(report_row.id),
        request_id=request_id,
        metadata={
            "share_id": str(share_row.id),
            "shared_with_user_id": str(payload.shared_with_user_id),
            "access_level": payload.access_level,
        },
    )
    await db.commit()
    return share_row


async def revoke_report_share_in_workspace(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    report_id: UUID,
    share_id: UUID,
    request_id: str | None = None,
) -> ReportShareRecord:
    """Revoke a previously granted workspace report share."""
    share_row = await ReportsRepository.get_share(
        db, workspace_id=workspace_id, report_id=report_id, share_id=share_id
    )
    if share_row is None:
        raise AppException("Report share record not found", status_code=404, code="share_not_found")

    share_row.is_revoked = True
    share_row.revoked_by_user_id = actor_user_id
    share_row.revoked_at = datetime.now(tz=UTC)
    add_audit_event(
        db,
        action="report.share_revoked",
        outcome="success",
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        resource_type="report_share",
        resource_id=str(share_row.id),
        request_id=request_id,
        metadata={"report_id": str(report_id)},
    )
    await db.commit()
    return share_row


async def find_finding_with_evidence(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    finding_id: str,
) -> FindingEvidenceDetailResponse:
    """Locate a finding across latest workspace report versions and return linked evidence."""
    rows = list(
        (
            await db.scalars(
                select(ResearchReportVersion)
                .where(ResearchReportVersion.workspace_id == workspace_id)
                .order_by(ResearchReportVersion.created_at.desc())
                .limit(50)
            )
        ).all()
    )
    for ver in rows:
        doc = GeneratedReportDocument.model_validate(ver.report_payload)
        for kf in doc.key_findings:
            if kf.finding_id == finding_id:
                ev_set = set(kf.evidence_refs)
                items = [e for e in doc.sources_and_evidence if e.evidence_id in ev_set]
                return FindingEvidenceDetailResponse(
                    finding=kf,
                    evidence_items=items,
                    calculation_ids=kf.calculation_refs,
                )

    raise AppException("Research finding not found", status_code=404, code="finding_not_found")
