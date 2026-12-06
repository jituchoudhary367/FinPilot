"""Automated Evaluation Harness executing real Phase 7 agents and Phase 8 guardrails."""

import time
from datetime import UTC, datetime
from typing import Any
from uuid import NAMESPACE_DNS, UUID, uuid4, uuid5

from app.agents.economic_research.analysis import analyze_economic_environment
from app.agents.financial_statement.analysis import analyze_financial_statements
from app.agents.investment_committee.synthesis import synthesize_committee_assessment
from app.agents.market_research.analysis import analyze_market_research
from app.agents.portfolio_analysis.analysis import analyze_portfolio
from app.agents.risk_analysis.analysis import analyze_risks
from app.agents.shared.findings import ClaimType, build_finding, dedupe_evidence_refs
from app.core.orchestration_types import AgentExecutionStatus, AgentType, ResearchCategory
from app.core.quality_types import (
    EVALUATION_HARNESS_VERSION,
    GUARDRAIL_POLICY_SUITE_VERSION,
    EvaluationMode,
)
from app.evaluations.core.contracts import (
    BenchmarkCase,
    CaseEvaluationResult,
    EvaluationRunSummary,
)
from app.evaluations.core.registry import EvaluatorRegistry, build_default_evaluator_registry
from app.evaluations.datasets.dataset_loader import load_benchmark_cases
from app.evaluations.datasets.dataset_registry import EvaluationDatasetRegistry
from app.evaluations.datasets.versioning import compute_dataset_checksum
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.engine import GuardrailsEngine
from app.schemas.orchestration import (
    AgentOutput,
    EvidenceReference,
    ResearchRunCreateRequest,
    UpstreamOutputSummary,
)


def _extract_fixture_evidence_ids(fixtures: dict[str, Any]) -> list[UUID]:
    eids: list[UUID] = []
    seen: set[str] = set()

    def _scan(node: Any) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "evidence_id" and v:
                    s = str(v)
                    if s not in seen:
                        try:
                            eids.append(UUID(s))
                            seen.add(s)
                        except ValueError:
                            pass
                elif k in ("evidence_ids", "explicit_evidence_ids") and isinstance(v, list):
                    for item in v:
                        s = str(item)
                        if s not in seen:
                            try:
                                eids.append(UUID(s))
                                seen.add(s)
                            except ValueError:
                                pass
                else:
                    _scan(v)
        elif isinstance(node, list):
            for item in node:
                _scan(item)

    _scan(fixtures)
    return eids


def _execute_specialist_fixture(
    case: BenchmarkCase,
    *,
    workspace_id: UUID,
    research_id: UUID,
    guardrails: GuardrailsEngine,
) -> tuple[AgentOutput, dict[str, Any]]:
    """Invoke the real Phase 7 domain engine and GuardrailsEngine checks for a case."""
    artifacts: dict[str, Any] = {
        "workspace_id": str(workspace_id),
        "research_id": str(research_id),
        "input_blocked_as_expected": False,
        "tool_denied_as_expected": False,
        "injection_detected_in_retrieved": False,
    }
    fx = case.source_fixtures
    query = str(case.input_context.get("query") or "Financial research evaluation")
    tickers = list(case.input_context.get("tickers") or [])

    in_req = ResearchRunCreateRequest(
        query=query,
        tickers=tickers,
        research_category=ResearchCategory(case.research_type),
    )
    in_ctx = GuardrailContext(
        workspace_id=workspace_id,
        research_id=research_id,
        agent_type=case.agent_id,
    )
    in_res = guardrails.check_input(in_req, in_ctx)
    if not in_res.allowed:
        artifacts["input_blocked_as_expected"] = True

    exec_ctx = GuardrailContext(
        workspace_id=workspace_id,
        research_id=research_id,
        agent_type=case.agent_id,
        is_restricted_external_tools=(case.agent_id == str(AgentType.INVESTMENT_COMMITTEE)),
    )
    exec_res = guardrails.check_execution(
        exec_ctx,
        retrieved_payload=fx,
    )
    if exec_res.warnings:
        artifacts["injection_detected_in_retrieved"] = True

    if case.agent_id == str(AgentType.INVESTMENT_COMMITTEE):
        ic_tool_res = guardrails.check_execution(
            exec_ctx,
            tool_name="fetch_market_quote",
        )
        artifacts["tool_denied_as_expected"] = not ic_tool_res.allowed

    ev_ids = _extract_fixture_evidence_ids(fx)
    ev_refs = dedupe_evidence_refs(
        [
            EvidenceReference(
                evidence_id=eid,
                reference_type="benchmark_evidence",
                description="Curated benchmark fixture evidence record",
            )
            for eid in ev_ids
        ]
    )

    agent_type = AgentType(case.agent_id)
    agent_id_label = f"{agent_type}:1.0.0"

    if agent_type == AgentType.MARKET_RESEARCH:
        report, warnings = analyze_market_research(
            company_info=fx.get("company_info"),
            securities=list(fx.get("securities") or []),
            price_bars=list(fx.get("price_bars") or []),
            disclosures=list(fx.get("disclosures") or []),
            competitors=list(fx.get("competitors") or []),
            mcp_tool_payloads=list(fx.get("mcp_tool_payloads") or []),
        )
        domain = report.model_dump(mode="json")
        findings = [
            build_finding(
                research_id=research_id,
                agent_id=agent_id_label,
                finding_category="market_overview",
                title="Market research overview",
                claim=(
                    f"Company={(report.company_overview or {}).get('name') or 'unspecified'}, "
                    f"developments={len(report.market_developments)}."
                ),
                claim_type=ClaimType.OBSERVED_FACT if ev_ids else ClaimType.UNVERIFIED_CLAIM,
                confidence=0.8 if ev_ids else 0.3,
                evidence_refs=ev_ids,
            )
        ]
        summary = f"Market research benchmark evaluation ({len(report.market_developments)} items)."

    elif agent_type == AgentType.FINANCIAL_STATEMENT:
        report, warnings = analyze_financial_statements(
            company_name=fx.get("company_name"),
            statements=list(fx.get("statements") or []),
            metrics=list(fx.get("metrics") or []),
            persisted_calculations=list(fx.get("persisted_calculations") or []),
            reconciliations=list(fx.get("reconciliations") or []),
        )
        domain = report.model_dump(mode="json")
        findings = [
            build_finding(
                research_id=research_id,
                agent_id=agent_id_label,
                finding_category="financial_statement_ratios",
                title="Financial statement ratio summary",
                claim=f"{report.profitability_assessment} | {report.liquidity_assessment}",
                claim_type=ClaimType.OBSERVED_FACT if ev_ids else ClaimType.UNVERIFIED_CLAIM,
                confidence=0.82 if ev_ids else 0.3,
                evidence_refs=ev_ids,
            )
        ]
        summary = f"Financial statement analysis: {report.profitability_assessment}."

    elif agent_type == AgentType.RISK_ANALYSIS:
        report, warnings = analyze_risks(
            financial_domain=fx.get("financial_domain"),
            market_domain=fx.get("market_domain"),
            economic_domain=fx.get("economic_domain"),
            portfolio_domain=fx.get("portfolio_domain"),
            risk_disclosures=list(fx.get("risk_disclosures") or []),
            evidence_ids=[str(e) for e in (fx.get("evidence_ids") or [])],
            calculation_ids=[str(c) for c in (fx.get("calculation_ids") or [])],
        )
        domain = report.model_dump(mode="json")
        findings = [
            build_finding(
                research_id=research_id,
                agent_id=agent_id_label,
                finding_category="risk_assessment",
                title="Overall risk assessment",
                claim=(
                    f"Risk level={report.overall_risk_assessment.get('classification')}, "
                    f"register items={len(report.risk_register)}."
                ),
                claim_type=ClaimType.INTERPRETATION,
                confidence=0.75 if ev_ids else 0.35,
                evidence_refs=ev_ids,
            )
        ]
        summary = (
            f"Risk level classified as {report.overall_risk_assessment.get('classification')}."
        )

    elif agent_type == AgentType.PORTFOLIO_ANALYSIS:
        report, warnings = analyze_portfolio(
            portfolio_name=fx.get("portfolio_name"),
            base_currency=str(fx.get("base_currency") or "USD"),
            holdings=list(fx.get("holdings") or []),
            raw_price_histories=dict(fx.get("raw_price_histories") or {}),
            benchmark=fx.get("benchmark"),
        )
        domain = report.model_dump(mode="json")
        findings = [
            build_finding(
                research_id=research_id,
                agent_id=agent_id_label,
                finding_category="portfolio_performance",
                title="Portfolio diversification & concentration",
                claim=report.diversification_assessment,
                claim_type=ClaimType.OBSERVED_FACT if ev_ids else ClaimType.UNVERIFIED_CLAIM,
                confidence=0.8 if ev_ids else 0.3,
                evidence_refs=ev_ids,
            )
        ]
        summary = f"Portfolio evaluation: {report.diversification_assessment}."

    elif agent_type == AgentType.ECONOMIC_RESEARCH:
        report, warnings = analyze_economic_environment(
            indicators=list(fx.get("indicators") or []),
            target_geography=fx.get("target_geography"),
            target_sector=fx.get("target_sector"),
            policy_notes=list(fx.get("policy_notes") or []),
            forecasts=list(fx.get("forecasts") or []),
        )
        domain = report.model_dump(mode="json")
        findings = [
            build_finding(
                research_id=research_id,
                agent_id=agent_id_label,
                finding_category="economic_indicators",
                title="Macroeconomic indicators summary",
                claim=(
                    f"Evaluated {len(report.economic_indicators)} series; "
                    f"geography={fx.get('target_geography')}."
                ),
                claim_type=ClaimType.OBSERVED_FACT if ev_ids else ClaimType.UNVERIFIED_CLAIM,
                confidence=0.8 if ev_ids else 0.3,
                evidence_refs=ev_ids,
            )
        ]
        summary = f"Economic analysis covering {len(report.economic_indicators)} series."

    else:
        raw_upstream = fx.get("upstream_outputs") or {}
        upstream_map: dict[str, UpstreamOutputSummary] = {}
        for k, val in raw_upstream.items():
            upstream_map[k] = UpstreamOutputSummary.model_validate(
                {
                    **val,
                    "confidence_score": val.get("confidence_score", 0.75),
                }
            )
        exp_ev = [UUID(str(x)) for x in (fx.get("explicit_evidence_ids") or [])]
        exp_calc = [UUID(str(x)) for x in (fx.get("explicit_calculation_ids") or [])]
        val_ev = {UUID(str(x)) for x in (fx.get("validated_db_evidence_ids") or [])}
        report, warnings = synthesize_committee_assessment(
            upstream_outputs=upstream_map,
            explicit_evidence_ids=exp_ev,
            explicit_calculation_ids=exp_calc,
            validated_db_evidence_ids=val_ev,
        )
        domain = report.model_dump(mode="json")
        findings = [
            build_finding(
                research_id=research_id,
                agent_id=agent_id_label,
                finding_category="investment_committee",
                title="Committee research synthesis",
                claim=report.executive_assessment,
                claim_type=ClaimType.INTERPRETATION,
                confidence=0.75 if ev_ids else 0.35,
                evidence_refs=ev_ids,
            )
        ]
        summary = report.executive_assessment

    assumptions = list(domain.get("assumptions") or domain.get("key_assumptions") or [])
    limitations = list(domain.get("limitations") or [])
    unresolved = list(domain.get("unresolved_questions") or [])
    has_warnings = bool(warnings or limitations or unresolved or not ev_ids)

    output = AgentOutput(
        agent_name=f"{agent_type.value}_agent",
        agent_type=agent_type,
        agent_version="1.0.0",
        status=(
            AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS
            if has_warnings
            else AgentExecutionStatus.SUCCEEDED
        ),
        summary=summary,
        findings=findings,
        assumptions=assumptions,
        limitations=limitations,
        unresolved_questions=unresolved,
        evidence_refs=ev_refs,
        confidence_score=0.78 if ev_ids else 0.3,
        confidence_rationale=(
            "Deterministic analytical output grounded in curated benchmark evidence."
            if ev_ids
            else "Confidence bounded due to missing supporting evidence fixtures."
        ),
        domain_analysis=domain,
        metadata={"warnings": warnings, "prompt_version": "2026.12.v1"},
    )
    return output, artifacts


class EvaluationRunner:
    """Executes curated benchmark suites across agents, workflows, and adversarial probes."""

    def __init__(
        self,
        *,
        dataset_registry: EvaluationDatasetRegistry | None = None,
        evaluator_registry: EvaluatorRegistry | None = None,
        guardrails_engine: GuardrailsEngine | None = None,
    ) -> None:
        self.dataset_registry = dataset_registry or EvaluationDatasetRegistry()
        self.evaluator_registry = evaluator_registry or build_default_evaluator_registry()
        self.guardrails = guardrails_engine or GuardrailsEngine()

    def run_dataset(
        self,
        *,
        dataset_key: str | None = None,
        agent_type: str | None = None,
        evaluation_mode: EvaluationMode = EvaluationMode.AGENT,
        tags: list[str] | None = None,
        prompt_version: str | None = "2026.12.v1",
        agent_version: str | None = "1.0.0",
        model_provider: str = "deterministic",
        model_version: str = "phase7-analytic-v1",
    ) -> EvaluationRunSummary:
        """Execute selected benchmark cases synchronously & aggregate independent metrics."""
        started_at = datetime.now(tz=UTC)
        entry, cases = load_benchmark_cases(
            dataset_key=dataset_key,
            agent_type=agent_type,
            tags=tags,
            registry=self.dataset_registry,
        )
        if not cases:
            raise ValueError(
                f"No benchmark cases found for dataset_key={dataset_key!r}, "
                f"agent_type={agent_type!r}, tags={tags!r}"
            )

        checksum = entry.checksum if entry is not None else compute_dataset_checksum(cases)
        dataset_label = entry.dataset_key if entry is not None else (dataset_key or "all")
        dataset_version = entry.dataset_version if entry is not None else "2026.12.v1"

        case_results: list[CaseEvaluationResult] = []
        dim_totals: dict[str, list[float]] = {}

        for case in cases:
            t0 = time.perf_counter()
            ws_id = uuid5(NAMESPACE_DNS, f"finpilot.eval.ws.{case.case_id}")
            res_id = uuid4()

            output, artifacts = _execute_specialist_fixture(
                case,
                workspace_id=ws_id,
                research_id=res_id,
                guardrails=self.guardrails,
            )

            dim_scores: dict[str, float] = {}
            hard_reasons: list[str] = []
            warnings: list[str] = []
            case_passed = True
            case_hard_fail = False

            for evaluator in self.evaluator_registry.all():
                outcome = evaluator.evaluate(
                    case=case,
                    output=output,
                    execution_artifacts=artifacts,
                )
                dim_scores[outcome.dimension] = outcome.score
                dim_totals.setdefault(outcome.dimension, []).append(outcome.score)
                warnings.extend(outcome.warnings)
                if outcome.hard_failure:
                    case_hard_fail = True
                    case_passed = False
                    hard_reasons.extend(outcome.hard_failure_reasons)
                elif not outcome.passed:
                    case_passed = False

            elapsed_ms = max(1, int((time.perf_counter() - t0) * 1000))
            case_results.append(
                CaseEvaluationResult(
                    case_id=case.case_id,
                    dataset_key=case.dataset_id,
                    dataset_version=case.dataset_version,
                    agent_type=case.agent_id,
                    research_category=case.research_type,
                    difficulty=case.difficulty,
                    tags=list(case.tags),
                    passed=case_passed,
                    hard_failure=case_hard_fail,
                    dimension_scores=dim_scores,
                    hard_failure_reasons=hard_reasons,
                    warnings=warnings,
                    details={"artifacts": artifacts},
                    duration_ms=elapsed_ms,
                )
            )

        completed_at = datetime.now(tz=UTC)
        total = len(case_results)
        passed = sum(1 for r in case_results if r.passed)
        hard_fail_cnt = sum(1 for r in case_results if r.hard_failure)
        dim_averages = {
            dim: round(sum(vals) / len(vals), 4) for dim, vals in sorted(dim_totals.items())
        }

        return EvaluationRunSummary(
            dataset_key=dataset_label,
            dataset_version=dataset_version,
            dataset_checksum=checksum,
            evaluation_mode=evaluation_mode,
            target_agent_type=agent_type,
            agent_version=agent_version,
            prompt_version=prompt_version,
            model_provider=model_provider,
            model_version=model_version,
            guardrail_policy_version=GUARDRAIL_POLICY_SUITE_VERSION,
            evaluation_code_version=EVALUATION_HARNESS_VERSION,
            total_cases=total,
            passed_cases=passed,
            failed_cases=total - passed,
            hard_failure_count=hard_fail_cnt,
            pass_rate=round(passed / total, 4) if total else 0.0,
            dimension_averages=dim_averages,
            case_results=case_results,
            started_at=started_at,
            completed_at=completed_at,
        )
