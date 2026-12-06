"""ResearchQAEngine executing complete post-workflow quality verification & gating."""

import time
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.orchestration_types import AgentExecutionStatus, AgentType
from app.core.quality_types import (
    EVALUATION_HARNESS_VERSION,
    QAStatus,
)
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.engine import GuardrailsEngine
from app.models.calculation_record import CalculationRecord
from app.models.evidence import EvidenceRecord
from app.models.orchestration import (
    AgentOutputRecord,
    ResearchRun,
    WorkflowExecution,
    WorkflowPlan,
    WorkflowTask,
)
from app.qa.contracts import ResearchQAEvaluation
from app.qa.gates import evaluate_quality_gates
from app.schemas.orchestration import AgentOutput
from app.verification.service import ClaimVerificationEngine


class ResearchQAEngine:
    """Centralized post-execution Research Quality Assurance service."""

    def __init__(
        self,
        *,
        guardrails: GuardrailsEngine | None = None,
        verifier: ClaimVerificationEngine | None = None,
    ) -> None:
        self.guardrails = guardrails or GuardrailsEngine()
        self.verifier = verifier or ClaimVerificationEngine()

    async def evaluate_research_run(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        run: ResearchRun,
        execution: WorkflowExecution | None = None,
        tasks: list[WorkflowTask] | None = None,
        outputs: list[AgentOutput] | None = None,
    ) -> ResearchQAEvaluation:
        """Run Stages 1-10 QA over persisted outputs, provenance, math, & policies."""
        started = time.perf_counter()

        # Load latest plan/execution/tasks/outputs if not already supplied by caller.
        if execution is None:
            execution = await db.scalar(
                select(WorkflowExecution)
                .where(
                    WorkflowExecution.workspace_id == workspace_id,
                    WorkflowExecution.run_id == run.id,
                )
                .order_by(WorkflowExecution.created_at.desc())
            )
        if tasks is None:
            t_stmt = select(WorkflowTask).where(
                WorkflowTask.workspace_id == workspace_id,
                WorkflowTask.run_id == run.id,
            )
            if execution is not None:
                t_stmt = t_stmt.where(WorkflowTask.execution_id == execution.id)
            tasks = list((await db.scalars(t_stmt)).all())

        if outputs is None:
            out_rows = list(
                (
                    await db.scalars(
                        select(AgentOutputRecord).where(
                            AgentOutputRecord.workspace_id == workspace_id,
                            AgentOutputRecord.run_id == run.id,
                        )
                    )
                ).all()
            )
            outputs = [
                AgentOutput.model_validate(r.raw_payload)
                for r in out_rows
                if isinstance(r.raw_payload, dict)
            ]

        plan = await db.scalar(
            select(WorkflowPlan)
            .where(WorkflowPlan.workspace_id == workspace_id, WorkflowPlan.run_id == run.id)
            .order_by(WorkflowPlan.created_at.desc())
        )

        # Workspace-owned evidence & calculation IDs for guardrail ownership validation.
        owned_eids = set(
            (
                await db.scalars(
                    select(EvidenceRecord.id).where(EvidenceRecord.workspace_id == workspace_id)
                )
            ).all()
        )
        owned_cids = set(
            (
                await db.scalars(
                    select(CalculationRecord.id).where(
                        CalculationRecord.workspace_id == workspace_id
                    )
                )
            ).all()
        )

        hard_failures: list[dict[str, Any]] = []
        warnings: list[dict[str, Any]] = []
        policy_violations_list: list[dict[str, Any]] = []
        consistency_issues: list[dict[str, Any]] = []
        completeness_issues: list[dict[str, Any]] = []
        agent_level_results: dict[str, Any] = {}

        # Stage 1 & 2: Workflow & task completeness.
        required_failures = [
            t
            for t in tasks
            if not t.is_optional
            and t.status
            in (
                str(AgentExecutionStatus.FAILED),
                str(AgentExecutionStatus.TIMED_OUT),
                str(AgentExecutionStatus.BLOCKED),
                str(AgentExecutionStatus.CANCELLED),
            )
        ]
        for t in required_failures:
            msg = (
                f"Required task {t.task_key!r} ({t.agent_type}) ended in failure state "
                f"{t.status}: {t.last_error_message or 'no error message'}"
            )
            completeness_issues.append({"task_key": t.task_key, "status": t.status, "reason": msg})
            hard_failures.append({"code": "REQUIRED_AGENT_FAILED", "message": msg})

        optional_incomplete = [
            t
            for t in tasks
            if t.is_optional
            and t.status
            in (
                str(AgentExecutionStatus.FAILED),
                str(AgentExecutionStatus.TIMED_OUT),
                str(AgentExecutionStatus.SKIPPED),
            )
        ]
        for t in optional_incomplete:
            msg = f"Optional task {t.task_key!r} ({t.agent_type}) ended with status={t.status}."
            completeness_issues.append({"task_key": t.task_key, "status": t.status, "reason": msg})
            warnings.append({"code": "OPTIONAL_TASK_INCOMPLETE", "message": msg})

        if plan and plan.skipped_agents:
            warnings.append(
                {
                    "code": "PLANNED_AGENTS_SKIPPED",
                    "message": f"Skipped agents by planner rule: {plan.skipped_agents}",
                }
            )

        # Stage 3 & 7: Per-agent output guardrails (schema, citations, advice, disclosure).
        blocking_policy_count = 0
        for out in outputs:
            agent_key = str(out.agent_type)
            ctx = GuardrailContext(
                workspace_id=workspace_id,
                research_id=run.id,
                agent_type=out.agent_type,
                workspace_owned_evidence_ids=owned_eids,
                workspace_owned_calculation_ids=owned_cids,
            )
            g_res = self.guardrails.check_output(out, ctx)
            for v in g_res.violations:
                v_dict = v.model_dump(mode="json")
                if v.decision == "block":
                    blocking_policy_count += 1
                    policy_violations_list.append(v_dict)
                    hard_failures.append({"code": v.rule_code, "message": v.message})
                else:
                    warnings.append({"code": v.rule_code, "message": v.message})

            agent_level_results[agent_key] = {
                "status": str(out.status),
                "confidence_score": out.confidence_score,
                "evidence_ref_count": len(out.evidence_refs),
                "calculation_ref_count": len(out.calculation_refs),
                "guardrail_decision": str(g_res.decision),
                "blocking_violations": len(g_res.blocking_violations),
                "warnings": len(g_res.warnings),
            }

            if str(out.agent_type) == str(AgentType.INVESTMENT_COMMITTEE):
                for conflict in (out.domain_analysis or {}).get("cross_agent_conflicts") or []:
                    consistency_issues.append(
                        {"source": "investment_committee", "conflict": str(conflict)}
                    )

        # Stage 4 & 5: Claim Extraction + Evidence & Phase 5 Numerical Verification.
        params = (run.research_context or {}).get("parameters") or {}
        holdings = params.get("portfolio_holdings")
        tickers = (run.research_context or {}).get("tickers") or []
        entity_ref = str(tickers[0]) if tickers else None
        ver_report = await self.verifier.verify_outputs(
            db,
            workspace_id=workspace_id,
            research_id=run.id,
            outputs=outputs,
            entity_reference=entity_ref,
            company_id=run.target_company_id,
            portfolio_holdings=holdings if isinstance(holdings, list) else None,
        )

        if ver_report.numerical_discrepancies:
            for disc in ver_report.numerical_discrepancies:
                hard_failures.append(
                    {
                        "code": "NUMERICAL_VERIFICATION_FAILED",
                        "message": disc.get("discrepancy_reason")
                        or f"Discrepancy in metric {disc.get('metric_name')}",
                    }
                )
        if ver_report.unsupported_count > 0:
            for m in ver_report.missing_evidence:
                hard_failures.append(
                    {
                        "code": "UNSUPPORTED_FACTUAL_CLAIM",
                        "message": f"{m.get('agent_type')}: {m.get('reason')}",
                    }
                )
        if ver_report.unverifiable_count > 0:
            warnings.append(
                {
                    "code": "UNVERIFIABLE_CLAIMS_PRESENT",
                    "message": (
                        f"{ver_report.unverifiable_count} claim(s) remain UNVERIFIABLE due to "
                        "missing workspace evidence or disclosures."
                    ),
                }
            )
        if ver_report.stale_evidence:
            warnings.append(
                {
                    "code": "STALE_EVIDENCE_DETECTED",
                    "message": (
                        f"{len(ver_report.stale_evidence)} evidence link(s) exceeded freshness."
                    ),
                }
            )
        if ver_report.conflicting_observations:
            consistency_issues.append(
                {
                    "source": "reconciliation_records",
                    "conflicts": ver_report.conflicting_observations,
                }
            )

        # Stage 9: Independent dimension scores (never used to hide blocking failures!).
        factuality_score = (
            1.0 if ver_report.contradicted_count == 0 and ver_report.unsupported_count == 0 else 0.0
        )
        verifiable_den = max(
            1,
            ver_report.total_claims - ver_report.not_applicable_count,
        )
        evidence_score = round(
            (ver_report.verified_count + 0.5 * ver_report.partially_verified_count)
            / verifiable_den,
            4,
        )
        if ver_report.total_claims == 0:
            evidence_score = 0.5 if not required_failures else 0.0
        numerical_score = 1.0 if not ver_report.numerical_discrepancies else 0.0
        policy_score = 1.0 if blocking_policy_count == 0 else 0.0
        completeness_score = round(
            max(0.0, 1.0 - 0.5 * len(required_failures) - 0.1 * len(optional_incomplete)),
            4,
        )
        consistency_score = 1.0 if not consistency_issues else 0.8

        dim_scores = {
            "factuality": factuality_score,
            "numerical_accuracy": numerical_score,
            "evidence_quality": evidence_score,
            "policy_compliance": policy_score,
            "completeness": completeness_score,
            "consistency": consistency_score,
        }
        overall_dec = Decimal(str(round(sum(dim_scores.values()) / max(1, len(dim_scores)), 4)))

        # Stage 10: Apply configurable quality gates.
        gate_results = evaluate_quality_gates(
            research_category=run.research_category,
            contradicted_claims=ver_report.contradicted_count,
            blocking_policy_violations=blocking_policy_count,
            unsupported_claims=ver_report.unsupported_count,
            required_agent_failures=len(required_failures),
            unverifiable_claims=ver_report.unverifiable_count,
            consistency_issue_count=len(consistency_issues),
            policy_version=self.guardrails.policy_version,
        )

        blocking_gate_failed = any(g.is_blocking and not g.passed for g in gate_results)
        if blocking_gate_failed or hard_failures:
            qa_status = QAStatus.FAILED
        elif warnings or consistency_issues or ver_report.unverifiable_count > 0:
            qa_status = QAStatus.PASSED_WITH_WARNINGS
        else:
            qa_status = QAStatus.PASSED

        elapsed_ms = max(1, int((time.perf_counter() - started) * 1000))
        return ResearchQAEvaluation(
            research_id=run.id,
            workspace_id=workspace_id,
            workflow_id=execution.id if execution else None,
            qa_status=qa_status,
            overall_score=overall_dec,
            dimension_scores=dim_scores,
            hard_failures=hard_failures,
            warnings=warnings,
            verified_claims=ver_report.verified_count,
            unsupported_claims=ver_report.unsupported_count,
            contradicted_claims=ver_report.contradicted_count,
            unverifiable_claims=ver_report.unverifiable_count,
            numerical_discrepancies=ver_report.numerical_discrepancies,
            missing_evidence=ver_report.missing_evidence,
            consistency_issues=consistency_issues,
            policy_violations=policy_violations_list,
            completeness_issues=completeness_issues,
            agent_level_results=agent_level_results,
            quality_gate_results=gate_results,
            verification_report=ver_report,
            policy_version=self.guardrails.policy_version,
            evaluation_version=EVALUATION_HARNESS_VERSION,
            qa_latency_ms=elapsed_ms,
        )
