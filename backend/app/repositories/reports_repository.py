"""Workspace-scoped repository for Research Reports, Versions, Exports, and Shares."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.membership import WorkspaceMembership
from app.models.reports import (
    ReportExportRecord,
    ReportShareRecord,
    ResearchReport,
    ResearchReportVersion,
)


class ReportsRepository:
    """Async repository encapsulating Phase 9 report persistence & pagination."""

    @staticmethod
    async def get_by_idempotency(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        idempotency_key: str,
    ) -> ResearchReport | None:
        """Fetch an existing workspace report matching idempotency_key."""
        return await db.scalar(
            select(ResearchReport).where(
                ResearchReport.workspace_id == workspace_id,
                ResearchReport.idempotency_key == idempotency_key,
            )
        )

    @staticmethod
    async def get_by_research(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        research_id: UUID,
    ) -> ResearchReport | None:
        """Fetch the report associated with a research run inside the active workspace."""
        return await db.scalar(
            select(ResearchReport)
            .where(
                ResearchReport.workspace_id == workspace_id,
                ResearchReport.research_id == research_id,
            )
            .order_by(ResearchReport.created_at.desc())
        )

    @staticmethod
    async def get_report(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        report_id: UUID,
    ) -> ResearchReport | None:
        """Fetch a single workspace-owned report by ID."""
        return await db.scalar(
            select(ResearchReport).where(
                ResearchReport.workspace_id == workspace_id,
                ResearchReport.id == report_id,
            )
        )

    @staticmethod
    async def list_reports(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        research_id: UUID | None = None,
        research_category: str | None = None,
        qa_status: str | None = None,
        search: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ResearchReport], int]:
        """List workspace reports with optional category, QA status, search, and date filters."""
        base = select(ResearchReport).where(ResearchReport.workspace_id == workspace_id)
        cnt = select(func.count(ResearchReport.id)).where(
            ResearchReport.workspace_id == workspace_id
        )
        if research_id is not None:
            base = base.where(ResearchReport.research_id == research_id)
            cnt = cnt.where(ResearchReport.research_id == research_id)
        if research_category:
            base = base.where(ResearchReport.research_category == research_category)
            cnt = cnt.where(ResearchReport.research_category == research_category)
        if qa_status:
            base = base.where(ResearchReport.qa_status_snapshot == qa_status)
            cnt = cnt.where(ResearchReport.qa_status_snapshot == qa_status)
        if search:
            pat = f"%{search.strip()}%"
            cond = ResearchReport.title.ilike(pat) | ResearchReport.entity_label.ilike(pat)
            base = base.where(cond)
            cnt = cnt.where(cond)
        if date_from:
            base = base.where(ResearchReport.created_at >= date_from)
            cnt = cnt.where(ResearchReport.created_at >= date_from)
        if date_to:
            base = base.where(ResearchReport.created_at <= date_to)
            cnt = cnt.where(ResearchReport.created_at <= date_to)

        rows = list(
            (
                await db.scalars(
                    base.order_by(ResearchReport.updated_at.desc()).limit(limit).offset(offset)
                )
            ).all()
        )
        total = int(await db.scalar(cnt) or 0)
        return rows, total

    @staticmethod
    async def get_version(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        report_id: UUID,
        version_number: int | None = None,
    ) -> ResearchReportVersion | None:
        """Fetch a specific immutable report version or the latest version when None."""
        stmt = select(ResearchReportVersion).where(
            ResearchReportVersion.workspace_id == workspace_id,
            ResearchReportVersion.report_id == report_id,
        )
        if version_number is not None:
            stmt = stmt.where(ResearchReportVersion.version_number == version_number)
        else:
            stmt = stmt.order_by(ResearchReportVersion.version_number.desc())
        return await db.scalar(stmt)

    @staticmethod
    async def list_versions(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        report_id: UUID,
    ) -> list[ResearchReportVersion]:
        """List all immutable report versions ordered newest first."""
        return list(
            (
                await db.scalars(
                    select(ResearchReportVersion)
                    .where(
                        ResearchReportVersion.workspace_id == workspace_id,
                        ResearchReportVersion.report_id == report_id,
                    )
                    .order_by(ResearchReportVersion.version_number.desc())
                )
            ).all()
        )

    @staticmethod
    async def list_exports(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        report_id: UUID,
    ) -> list[ReportExportRecord]:
        """List export audit logs for a workspace report."""
        return list(
            (
                await db.scalars(
                    select(ReportExportRecord)
                    .where(
                        ReportExportRecord.workspace_id == workspace_id,
                        ReportExportRecord.report_id == report_id,
                    )
                    .order_by(ReportExportRecord.created_at.desc())
                )
            ).all()
        )

    @staticmethod
    async def list_shares(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        report_id: UUID,
    ) -> list[ReportShareRecord]:
        """List workspace sharing records for a report."""
        return list(
            (
                await db.scalars(
                    select(ReportShareRecord)
                    .where(
                        ReportShareRecord.workspace_id == workspace_id,
                        ReportShareRecord.report_id == report_id,
                    )
                    .order_by(ReportShareRecord.created_at.desc())
                )
            ).all()
        )

    @staticmethod
    async def get_share(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        report_id: UUID,
        share_id: UUID,
    ) -> ReportShareRecord | None:
        """Fetch one workspace-scoped share grant."""
        return await db.scalar(
            select(ReportShareRecord).where(
                ReportShareRecord.workspace_id == workspace_id,
                ReportShareRecord.report_id == report_id,
                ReportShareRecord.id == share_id,
            )
        )

    @staticmethod
    async def is_active_workspace_member(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Return True iff target user holds an active membership in the same workspace."""
        row = await db.scalar(
            select(WorkspaceMembership.id).where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.user_id == user_id,
                WorkspaceMembership.status == "active",
            )
        )
        return row is not None
