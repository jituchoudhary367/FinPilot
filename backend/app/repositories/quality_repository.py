"""Workspace-scoped PostgreSQL repository for guardrails, verification, evals, QA, & feedback."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.quality import (
    ClaimVerificationRecord,
    EvaluationCaseResult,
    EvaluationDataset,
    EvaluationDatasetVersion,
    EvaluationRun,
    GuardrailPolicyVersion,
    GuardrailViolation,
    QualityFeedbackRecord,
    QualityGateOutcome,
    RegressionComparison,
    ResearchQAReport,
)


class QualityRepository:
    """Async repository encapsulating Phase 8 quality persistence & pagination."""

    @staticmethod
    async def list_policies(
        db: AsyncSession,
        *,
        active_only: bool = True,
    ) -> list[GuardrailPolicyVersion]:
        """List versioned guardrail policies ordered by policy_id."""
        stmt = select(GuardrailPolicyVersion).order_by(GuardrailPolicyVersion.policy_id.asc())
        if active_only:
            stmt = stmt.where(GuardrailPolicyVersion.is_active.is_(True))
        return list((await db.scalars(stmt)).all())

    @staticmethod
    async def list_violations(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        stage: str | None = None,
        severity: str | None = None,
        research_id: UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[GuardrailViolation], int]:
        """Return paginated workspace guardrail violations filtered optionally."""
        base = select(GuardrailViolation).where(GuardrailViolation.workspace_id == workspace_id)
        cnt_stmt = select(func.count(GuardrailViolation.id)).where(
            GuardrailViolation.workspace_id == workspace_id
        )
        if stage:
            base = base.where(GuardrailViolation.stage == stage)
            cnt_stmt = cnt_stmt.where(GuardrailViolation.stage == stage)
        if severity:
            base = base.where(GuardrailViolation.severity == severity)
            cnt_stmt = cnt_stmt.where(GuardrailViolation.severity == severity)
        if research_id:
            base = base.where(GuardrailViolation.research_id == research_id)
            cnt_stmt = cnt_stmt.where(GuardrailViolation.research_id == research_id)

        rows = list(
            (
                await db.scalars(
                    base.order_by(GuardrailViolation.created_at.desc()).limit(limit).offset(offset)
                )
            ).all()
        )
        total = int(await db.scalar(cnt_stmt) or 0)
        return rows, total

    @staticmethod
    async def get_latest_qa_report(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        research_id: UUID,
    ) -> ResearchQAReport | None:
        """Fetch the latest versioned QA report for a research run."""
        return await db.scalar(
            select(ResearchQAReport)
            .where(
                ResearchQAReport.workspace_id == workspace_id,
                ResearchQAReport.research_id == research_id,
            )
            .order_by(ResearchQAReport.qa_version.desc(), ResearchQAReport.created_at.desc())
        )

    @staticmethod
    async def get_max_qa_version(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        research_id: UUID,
    ) -> int:
        """Return max persisted QA version number for a research run (0 if none)."""
        val = await db.scalar(
            select(func.max(ResearchQAReport.qa_version)).where(
                ResearchQAReport.workspace_id == workspace_id,
                ResearchQAReport.research_id == research_id,
            )
        )
        return int(val or 0)

    @staticmethod
    async def list_gate_outcomes(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        qa_id: UUID,
    ) -> list[QualityGateOutcome]:
        """List quality gate outcomes belonging to a QA report."""
        return list(
            (
                await db.scalars(
                    select(QualityGateOutcome)
                    .where(
                        QualityGateOutcome.workspace_id == workspace_id,
                        QualityGateOutcome.qa_id == qa_id,
                    )
                    .order_by(QualityGateOutcome.gate_name.asc())
                )
            ).all()
        )

    @staticmethod
    async def list_claims(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        research_id: UUID,
        qa_report_id: UUID | None = None,
        status_filter: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[ClaimVerificationRecord], int]:
        """List claim verification results for a research run cleanly paginated."""
        base = select(ClaimVerificationRecord).where(
            ClaimVerificationRecord.workspace_id == workspace_id,
            ClaimVerificationRecord.research_id == research_id,
        )
        cnt_stmt = select(func.count(ClaimVerificationRecord.id)).where(
            ClaimVerificationRecord.workspace_id == workspace_id,
            ClaimVerificationRecord.research_id == research_id,
        )
        if qa_report_id:
            base = base.where(ClaimVerificationRecord.qa_report_id == qa_report_id)
            cnt_stmt = cnt_stmt.where(ClaimVerificationRecord.qa_report_id == qa_report_id)
        if status_filter:
            base = base.where(ClaimVerificationRecord.verification_status == status_filter)
            cnt_stmt = cnt_stmt.where(ClaimVerificationRecord.verification_status == status_filter)

        rows = list(
            (
                await db.scalars(
                    base.order_by(ClaimVerificationRecord.created_at.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
        )
        total = int(await db.scalar(cnt_stmt) or 0)
        return rows, total

    @staticmethod
    async def ensure_dataset_records(
        db: AsyncSession,
        *,
        dataset_key: str,
        name: str,
        agent_type: str | None,
        research_category: str | None,
        description: str,
        dataset_version: str,
        case_count: int,
        checksum: str,
    ) -> EvaluationDataset:
        """Get or create dataset and immutable version snapshot row."""
        ds = await db.scalar(
            select(EvaluationDataset).where(EvaluationDataset.dataset_key == dataset_key)
        )
        if ds is None:
            ds = EvaluationDataset(
                dataset_key=dataset_key,
                name=name,
                agent_type=agent_type,
                research_category=research_category,
                description=description,
            )
            db.add(ds)
            await db.flush()

        ver = await db.scalar(
            select(EvaluationDatasetVersion).where(
                EvaluationDatasetVersion.dataset_id == ds.id,
                EvaluationDatasetVersion.dataset_version == dataset_version,
            )
        )
        if ver is None:
            ver = EvaluationDatasetVersion(
                dataset_id=ds.id,
                dataset_version=dataset_version,
                case_count=case_count,
                cases_checksum=checksum,
                dataset_metadata={"agent_type": agent_type, "research_category": research_category},
            )
            db.add(ver)
            await db.flush()
        return ds

    @staticmethod
    async def get_eval_run(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
    ) -> EvaluationRun | None:
        """Fetch a single workspace-scoped evaluation run."""
        return await db.scalar(
            select(EvaluationRun).where(
                EvaluationRun.workspace_id == workspace_id,
                EvaluationRun.id == run_id,
            )
        )

    @staticmethod
    async def list_eval_runs(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        agent_type: str | None = None,
        dataset_key: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[EvaluationRun], int]:
        """List workspace evaluation runs ordered newest first."""
        base = select(EvaluationRun).where(EvaluationRun.workspace_id == workspace_id)
        cnt_stmt = select(func.count(EvaluationRun.id)).where(
            EvaluationRun.workspace_id == workspace_id
        )
        if agent_type:
            base = base.where(EvaluationRun.target_agent_type == agent_type)
            cnt_stmt = cnt_stmt.where(EvaluationRun.target_agent_type == agent_type)
        if dataset_key:
            base = base.where(EvaluationRun.dataset_key == dataset_key)
            cnt_stmt = cnt_stmt.where(EvaluationRun.dataset_key == dataset_key)

        rows = list(
            (
                await db.scalars(
                    base.order_by(EvaluationRun.created_at.desc()).limit(limit).offset(offset)
                )
            ).all()
        )
        total = int(await db.scalar(cnt_stmt) or 0)
        return rows, total

    @staticmethod
    async def list_eval_case_results(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run_id: UUID,
    ) -> list[EvaluationCaseResult]:
        """List all case results for an evaluation run."""
        return list(
            (
                await db.scalars(
                    select(EvaluationCaseResult)
                    .where(
                        EvaluationCaseResult.workspace_id == workspace_id,
                        EvaluationCaseResult.run_id == run_id,
                    )
                    .order_by(EvaluationCaseResult.case_id.asc())
                )
            ).all()
        )

    @staticmethod
    async def list_regressions(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[RegressionComparison], int]:
        """List regression comparison records ordered newest first."""
        base = select(RegressionComparison).where(RegressionComparison.workspace_id == workspace_id)
        cnt_stmt = select(func.count(RegressionComparison.id)).where(
            RegressionComparison.workspace_id == workspace_id
        )
        rows = list(
            (
                await db.scalars(
                    base.order_by(RegressionComparison.created_at.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
        )
        total = int(await db.scalar(cnt_stmt) or 0)
        return rows, total

    @staticmethod
    async def list_feedback(
        db: AsyncSession,
        *,
        workspace_id: UUID,
        research_id: UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[QualityFeedbackRecord], int]:
        """List auditable quality feedback entries."""
        base = select(QualityFeedbackRecord).where(
            QualityFeedbackRecord.workspace_id == workspace_id
        )
        cnt_stmt = select(func.count(QualityFeedbackRecord.id)).where(
            QualityFeedbackRecord.workspace_id == workspace_id
        )
        if research_id:
            base = base.where(QualityFeedbackRecord.research_id == research_id)
            cnt_stmt = cnt_stmt.where(QualityFeedbackRecord.research_id == research_id)
        rows = list(
            (
                await db.scalars(
                    base.order_by(QualityFeedbackRecord.created_at.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
        )
        total = int(await db.scalar(cnt_stmt) or 0)
        return rows, total
