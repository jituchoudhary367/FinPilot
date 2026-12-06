"""Application service for Guardrails persistence, Research QA, Evaluations, & Feedback."""

import json
import logging
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.core.quality_types import QAStatus
from app.evaluations.core.runner import EvaluationRunner
from app.evaluations.datasets.dataset_registry import EvaluationDatasetRegistry
from app.evaluations.regression.comparator import compare_evaluation_runs
from app.guardrails.core.contracts import GuardrailEvaluationResult
from app.models.orchestration import ResearchRun, WorkflowExecution, WorkflowTask
from app.models.quality import (
    ClaimVerificationRecord,
    EvaluationCaseResult,
    EvaluationRun,
    GuardrailViolation,
    QualityFeedbackRecord,
    QualityGateOutcome,
    RegressionComparison,
    ResearchQAReport,
)
from app.qa.contracts import ResearchQAEvaluation
from app.qa.engine import ResearchQAEngine
from app.qa.remediation import MAX_QA_RERUNS
from app.repositories.orchestration_repository import OrchestrationRepository
from app.repositories.quality_repository import QualityRepository
from app.schemas.quality import (
    ClaimVerificationResponse,
    EvaluationRunCreateRequest,
    QualityFeedbackCreateRequest,
    QualityGateOutcomeResponse,
    QualityMetricsResponse,
    ResearchQAReportResponse,
    ResearchVerificationSummaryResponse,
)
from app.services.audit import add_audit_event

_logger = logging.getLogger(__name__)


async def persist_guardrail_result(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    result: GuardrailEvaluationResult,
    research_id: UUID | None = None,
    agent_execution_id: UUID | None = None,
    actor_user_id: UUID | None = None,
) -> list[GuardrailViolation]:
    """Persist any violations/warnings produced by GuardrailsEngine."""
    rows: list[GuardrailViolation] = []
    for v in result.violations:
        row = GuardrailViolation(
            id=uuid4(),
            workspace_id=workspace_id,
            research_id=research_id,
            agent_execution_id=agent_execution_id,
            stage=str(v.stage),
            policy_id=v.policy_id,
            policy_version=v.policy_version,
            rule_code=v.rule_code,
            severity=str(v.severity),
            decision=str(v.decision),
            agent_type=v.agent_type,
            message=v.message,
            details=v.details,
            blocked=(v.decision == "block"),
            actor_user_id=actor_user_id,
        )
        db.add(row)
        rows.append(row)
    if rows:
        await db.flush()
    return rows


async def persist_qa_evaluation(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    run: ResearchRun,
    evaluation: ResearchQAEvaluation,
    rerun_reason: str | None = None,
    actor_user_id: UUID | None = None,
) -> tuple[ResearchQAReport, ResearchQAEvaluation]:
    """Persist new versioned ResearchQAReport, gate outcomes, and claim verifications."""
    next_ver = (
        await QualityRepository.get_max_qa_version(
            db, workspace_id=workspace_id, research_id=run.id
        )
        + 1
    )

    qa_row = ResearchQAReport(
        id=uuid4(),
        workspace_id=workspace_id,
        research_id=run.id,
        workflow_id=evaluation.workflow_id,
        qa_version=next_ver,
        rerun_reason=rerun_reason,
        qa_status=str(evaluation.qa_status),
        overall_score=evaluation.overall_score,
        dimension_scores=evaluation.dimension_scores,
        hard_failures=evaluation.hard_failures,
        warnings=evaluation.warnings,
        verified_claims=evaluation.verified_claims,
        unsupported_claims=evaluation.unsupported_claims,
        contradicted_claims=evaluation.contradicted_claims,
        unverifiable_claims=evaluation.unverifiable_claims,
        numerical_discrepancies=evaluation.numerical_discrepancies,
        missing_evidence=evaluation.missing_evidence,
        consistency_issues=evaluation.consistency_issues,
        policy_violations=evaluation.policy_violations,
        completeness_issues=evaluation.completeness_issues,
        agent_level_results=evaluation.agent_level_results,
        policy_version=evaluation.policy_version,
        evaluation_version=evaluation.evaluation_version,
        qa_latency_ms=evaluation.qa_latency_ms,
        triggered_by_user_id=actor_user_id,
    )
    db.add(qa_row)
    await db.flush()

    for gate in evaluation.quality_gate_results:
        db.add(
            QualityGateOutcome(
                id=uuid4(),
                workspace_id=workspace_id,
                qa_id=qa_row.id,
                research_id=run.id,
                gate_name=gate.gate_name,
                metric_name=gate.metric_name,
                threshold_value=gate.threshold_value,
                observed_value=gate.observed_value,
                severity=gate.severity,
                is_blocking=gate.is_blocking,
                passed=gate.passed,
                research_category=gate.research_category,
                policy_version=gate.policy_version,
                reason=gate.reason,
            )
        )

    if evaluation.verification_report is not None:
        for claim in evaluation.verification_report.results:
            db.add(
                ClaimVerificationRecord(
                    id=uuid4(),
                    workspace_id=workspace_id,
                    research_id=run.id,
                    qa_report_id=qa_row.id,
                    agent_id=claim.agent_id,
                    agent_version=claim.agent_version,
                    claim_id=claim.claim_id,
                    claim_text=claim.claim_text,
                    claim_type=claim.claim_type,
                    claim_category=str(claim.claim_category),
                    entity_reference=claim.entity_reference,
                    metric_reference=claim.metric_reference,
                    period=claim.period,
                    unit=claim.unit,
                    currency=claim.currency,
                    source_timestamp=claim.source_timestamp,
                    evidence_ids=[str(eid) for eid in claim.evidence_ids],
                    calculation_ids=[str(cid) for cid in claim.calculation_ids],
                    verification_status=str(claim.verification_status),
                    numerical_comparison=(
                        claim.numerical_comparison.model_dump(mode="json")
                        if claim.numerical_comparison
                        else None
                    ),
                    discrepancy_details=claim.discrepancy_details,
                    verification_method=claim.verification_method,
                    verifier_version=claim.verifier_version,
                    remaining_uncertainty=claim.remaining_uncertainty,
                )
            )

    await db.flush()
    _logger.info(
        "Research QA evaluated",
        extra={
            "workspace_id": str(workspace_id),
            "research_id": str(run.id),
            "qa_id": str(qa_row.id),
            "qa_version": next_ver,
            "qa_status": str(evaluation.qa_status),
            "qa_latency_ms": evaluation.qa_latency_ms,
        },
    )
    return qa_row, evaluation


async def run_and_persist_research_qa(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    run: ResearchRun,
    execution: WorkflowExecution | None = None,
    tasks: list[WorkflowTask] | None = None,
    rerun_reason: str | None = None,
    actor_user_id: UUID | None = None,
    enforce_rerun_cap: bool = False,
) -> tuple[ResearchQAReport, ResearchQAEvaluation]:
    """Execute ResearchQAEngine on a research run and persist versioned QA artifacts."""
    if enforce_rerun_cap:
        max_ver = await QualityRepository.get_max_qa_version(
            db, workspace_id=workspace_id, research_id=run.id
        )
        if max_ver >= MAX_QA_RERUNS:
            raise AppException(
                f"Maximum QA re-run limit ({MAX_QA_RERUNS}) reached for this research run",
                status_code=429,
                code="qa_rerun_limit_exceeded",
            )

    qa_engine = ResearchQAEngine()
    evaluation = await qa_engine.evaluate_research_run(
        db,
        workspace_id=workspace_id,
        run=run,
        execution=execution,
        tasks=tasks,
    )
    return await persist_qa_evaluation(
        db,
        workspace_id=workspace_id,
        run=run,
        evaluation=evaluation,
        rerun_reason=rerun_reason,
        actor_user_id=actor_user_id,
    )


async def build_qa_report_response(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    qa_row: ResearchQAReport,
) -> ResearchQAReportResponse:
    """Assemble ResearchQAReportResponse with attached quality gate outcomes."""
    gates = await QualityRepository.list_gate_outcomes(
        db, workspace_id=workspace_id, qa_id=qa_row.id
    )
    payload = ResearchQAReportResponse.model_validate(qa_row)
    payload.quality_gate_results = [QualityGateOutcomeResponse.model_validate(g) for g in gates]
    return payload


async def build_verification_summary(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    research_id: UUID,
) -> ResearchVerificationSummaryResponse:
    """Return latest QA report plus verified/unsupported/unverifiable breakdown and claims."""
    run = await OrchestrationRepository.get_run(db, workspace_id=workspace_id, run_id=research_id)
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")

    qa_row = await QualityRepository.get_latest_qa_report(
        db, workspace_id=workspace_id, research_id=research_id
    )
    qa_resp = (
        await build_qa_report_response(db, workspace_id=workspace_id, qa_row=qa_row)
        if qa_row
        else None
    )
    claims, _ = await QualityRepository.list_claims(
        db,
        workspace_id=workspace_id,
        research_id=research_id,
        qa_report_id=qa_row.id if qa_row else None,
        limit=500,
        offset=0,
    )
    counts = {
        "VERIFIED": 0,
        "PARTIALLY_VERIFIED": 0,
        "UNSUPPORTED": 0,
        "CONTRADICTED": 0,
        "UNVERIFIABLE": 0,
        "NOT_APPLICABLE": 0,
    }
    for c in claims:
        if c.verification_status in counts:
            counts[c.verification_status] += 1

    return ResearchVerificationSummaryResponse(
        research_id=research_id,
        qa_report=qa_resp,
        total_claims=len(claims),
        verified_claims=counts["VERIFIED"],
        partially_verified_claims=counts["PARTIALLY_VERIFIED"],
        unsupported_claims=counts["UNSUPPORTED"],
        contradicted_claims=counts["CONTRADICTED"],
        unverifiable_claims=counts["UNVERIFIABLE"],
        not_applicable_claims=counts["NOT_APPLICABLE"],
        claims=[ClaimVerificationResponse.model_validate(c) for c in claims],
    )


async def execute_and_persist_evaluation(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    payload: EvaluationRunCreateRequest,
    request_id: str | None = None,
) -> tuple[EvaluationRun, list[EvaluationCaseResult]]:
    """Run EvaluationRunner against curated benchmarks and persist run + case results."""
    ds_reg = EvaluationDatasetRegistry()
    runner = EvaluationRunner(dataset_registry=ds_reg)

    try:
        summary = runner.run_dataset(
            dataset_key=payload.dataset_key,
            agent_type=payload.agent_type,
            evaluation_mode=payload.evaluation_mode,
            tags=payload.tags or None,
            agent_version=payload.agent_version,
            prompt_version=payload.prompt_version,
            model_provider=payload.model_provider,
            model_version=payload.model_version,
        )
    except ValueError as exc:
        raise AppException(str(exc), status_code=404, code="evaluation_dataset_not_found") from exc

    ds_entry = ds_reg.get(summary.dataset_key)
    ds_row = await QualityRepository.ensure_dataset_records(
        db,
        dataset_key=summary.dataset_key,
        name=ds_entry.name if ds_entry else f"Filtered Suite ({summary.dataset_key})",
        agent_type=ds_entry.agent_type if ds_entry else payload.agent_type,
        research_category=ds_entry.research_category if ds_entry else None,
        description=(
            ds_entry.description
            if ds_entry
            else f"Curated evaluation cases filtered by {summary.dataset_key}"
        ),
        dataset_version=summary.dataset_version,
        case_count=summary.total_cases,
        checksum=summary.dataset_checksum,
    )

    run_row = EvaluationRun(
        id=uuid4(),
        workspace_id=workspace_id,
        dataset_id=ds_row.id,
        dataset_key=summary.dataset_key,
        dataset_version=summary.dataset_version,
        evaluation_mode=str(summary.evaluation_mode),
        target_agent_type=summary.target_agent_type,
        agent_version=summary.agent_version,
        prompt_version=summary.prompt_version,
        model_provider=summary.model_provider,
        model_version=summary.model_version,
        guardrail_policy_version=summary.guardrail_policy_version,
        evaluation_code_version=summary.evaluation_code_version,
        execution_config={
            "tags": payload.tags,
            "checksum": summary.dataset_checksum,
            "pass_rate": summary.pass_rate,
        },
        status="completed",
        total_cases=summary.total_cases,
        passed_cases=summary.passed_cases,
        failed_cases=summary.failed_cases,
        hard_failure_count=summary.hard_failure_count,
        dimension_summary={
            "pass_rate": summary.pass_rate,
            "dimensions": summary.dimension_averages,
        },
        started_at=summary.started_at,
        completed_at=summary.completed_at,
        triggered_by_user_id=user_id,
    )
    db.add(run_row)
    await db.flush()

    case_rows: list[EvaluationCaseResult] = []
    for c in summary.case_results:
        c_row = EvaluationCaseResult(
            id=uuid4(),
            workspace_id=workspace_id,
            run_id=run_row.id,
            case_id=c.case_id,
            agent_type=c.agent_type,
            research_category=c.research_category,
            difficulty=c.difficulty,
            tags=c.tags,
            passed=c.passed,
            hard_failure=c.hard_failure,
            dimension_scores=c.dimension_scores,
            hard_failure_reasons=c.hard_failure_reasons,
            warnings=c.warnings,
            details=json.loads(json.dumps(c.details, default=str)),
            duration_ms=c.duration_ms,
        )
        db.add(c_row)
        case_rows.append(c_row)

    add_audit_event(
        db,
        action="evaluation.run_completed",
        outcome="success",
        workspace_id=workspace_id,
        actor_user_id=user_id,
        resource_type="evaluation_run",
        resource_id=str(run_row.id),
        request_id=request_id,
        metadata={
            "dataset_key": summary.dataset_key,
            "pass_rate": summary.pass_rate,
            "hard_failure_count": summary.hard_failure_count,
        },
    )
    await db.commit()
    return run_row, case_rows


async def compare_and_persist_regression(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    baseline_run_id: UUID,
    candidate_run_id: UUID,
    request_id: str | None = None,
) -> RegressionComparison:
    """Compare two workspace-owned evaluation runs and persist RegressionComparison."""
    baseline = await QualityRepository.get_eval_run(
        db, workspace_id=workspace_id, run_id=baseline_run_id
    )
    candidate = await QualityRepository.get_eval_run(
        db, workspace_id=workspace_id, run_id=candidate_run_id
    )
    if baseline is None or candidate is None:
        raise AppException(
            "Baseline or candidate evaluation run not found in workspace",
            status_code=404,
            code="evaluation_run_not_found",
        )

    b_pass = float(baseline.dimension_summary.get("pass_rate", 0.0))
    c_pass = float(candidate.dimension_summary.get("pass_rate", 0.0))
    b_dims = {k: float(v) for k, v in (baseline.dimension_summary.get("dimensions") or {}).items()}
    c_dims = {k: float(v) for k, v in (candidate.dimension_summary.get("dimensions") or {}).items()}

    cmp_res = compare_evaluation_runs(
        baseline_pass_rate=b_pass,
        baseline_hard_failures=baseline.hard_failure_count,
        baseline_dimensions=b_dims,
        candidate_pass_rate=c_pass,
        candidate_hard_failures=candidate.hard_failure_count,
        candidate_dimensions=c_dims,
    )
    row = RegressionComparison(
        id=uuid4(),
        workspace_id=workspace_id,
        baseline_run_id=baseline.id,
        candidate_run_id=candidate.id,
        regression_detected=cmp_res.regression_detected,
        severity=str(cmp_res.severity),
        metric_deltas=cmp_res.metric_deltas,
        regressions=cmp_res.regressions,
        improvements=cmp_res.improvements,
        summary=cmp_res.summary,
    )
    db.add(row)
    add_audit_event(
        db,
        action="evaluation.regression_compared",
        outcome="success",
        workspace_id=workspace_id,
        actor_user_id=user_id,
        resource_type="regression_comparison",
        resource_id=str(row.id),
        request_id=request_id,
        metadata={
            "regression_detected": cmp_res.regression_detected,
            "severity": str(cmp_res.severity),
        },
    )
    await db.commit()
    return row


async def create_quality_feedback(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    user_id: UUID,
    payload: QualityFeedbackCreateRequest,
    request_id: str | None = None,
) -> QualityFeedbackRecord:
    """Persist an auditable quality feedback record scoped strictly to workspace."""
    run = await OrchestrationRepository.get_run(
        db, workspace_id=workspace_id, run_id=payload.research_id
    )
    if run is None:
        raise AppException("Research run not found", status_code=404, code="research_run_not_found")

    row = QualityFeedbackRecord(
        id=uuid4(),
        workspace_id=workspace_id,
        research_id=payload.research_id,
        report_id=payload.report_id,
        agent_output_id=payload.agent_output_id,
        agent_type=payload.agent_type,
        claim_id=payload.claim_id,
        feedback_category=str(payload.feedback_category),
        severity=str(payload.severity),
        comment=payload.comment,
        suggested_correction=payload.suggested_correction,
        review_status="recorded",
        submitted_by_user_id=user_id,
    )
    db.add(row)
    add_audit_event(
        db,
        action="quality.feedback_recorded",
        outcome="success",
        workspace_id=workspace_id,
        actor_user_id=user_id,
        resource_type="quality_feedback",
        resource_id=str(row.id),
        request_id=request_id,
        metadata={
            "research_id": str(payload.research_id),
            "category": str(payload.feedback_category),
            "severity": str(payload.severity),
        },
    )
    await db.commit()
    return row


async def get_workspace_quality_metrics(
    db: AsyncSession,
    *,
    workspace_id: UUID,
) -> QualityMetricsResponse:
    """Aggregate QA, claim verification, guardrail violations, evaluation, & latency metrics."""
    qa_rows = list(
        (
            await db.scalars(
                select(ResearchQAReport).where(ResearchQAReport.workspace_id == workspace_id)
            )
        ).all()
    )
    status_counts: dict[str, int] = {}
    verified_tot = unsupported_tot = contradicted_tot = unverifiable_tot = 0
    latencies: list[int] = []
    for q in qa_rows:
        status_counts[q.qa_status] = status_counts.get(q.qa_status, 0) + 1
        verified_tot += q.verified_claims
        unsupported_tot += q.unsupported_claims
        contradicted_tot += q.contradicted_claims
        unverifiable_tot += q.unverifiable_claims
        if q.qa_latency_ms > 0:
            latencies.append(q.qa_latency_ms)

    passed_like = status_counts.get(str(QAStatus.PASSED), 0) + status_counts.get(
        str(QAStatus.PASSED_WITH_WARNINGS), 0
    )
    qa_pass_rate = round(passed_like / len(qa_rows), 4) if qa_rows else 0.0

    viol_total = int(
        await db.scalar(
            select(func.count(GuardrailViolation.id)).where(
                GuardrailViolation.workspace_id == workspace_id
            )
        )
        or 0
    )
    viol_blocked = int(
        await db.scalar(
            select(func.count(GuardrailViolation.id)).where(
                GuardrailViolation.workspace_id == workspace_id,
                GuardrailViolation.blocked.is_(True),
            )
        )
        or 0
    )
    eval_runs, eval_total = await QualityRepository.list_eval_runs(
        db, workspace_id=workspace_id, limit=1, offset=0
    )
    latest_eval_rate = (
        float(eval_runs[0].dimension_summary.get("pass_rate", 0.0)) if eval_runs else None
    )
    fb_total = int(
        await db.scalar(
            select(func.count(QualityFeedbackRecord.id)).where(
                QualityFeedbackRecord.workspace_id == workspace_id
            )
        )
        or 0
    )

    return QualityMetricsResponse(
        workspace_id=workspace_id,
        total_qa_reports=len(qa_rows),
        qa_status_counts=status_counts,
        qa_pass_rate=qa_pass_rate,
        total_verified_claims=verified_tot,
        total_unsupported_claims=unsupported_tot,
        total_contradicted_claims=contradicted_tot,
        total_unverifiable_claims=unverifiable_tot,
        guardrail_violation_count=viol_total,
        guardrail_blocked_count=viol_blocked,
        evaluation_run_count=eval_total,
        latest_evaluation_pass_rate=latest_eval_rate,
        feedback_count=fb_total,
        average_qa_latency_ms=round(sum(latencies) / len(latencies), 2) if latencies else None,
    )
