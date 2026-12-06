"""Specialized Risk Analysis Agent combining specialist outputs and DB records."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.agents.base import AgentSpec
from app.agents.mcp_bridge import AgentMCPBridge
from app.agents.risk_analysis.analysis import analyze_risks
from app.agents.risk_analysis.prompts import (
    RISK_ANALYSIS_PROMPT_VERSION,
    RISK_ANALYSIS_SYSTEM_PROMPT,
)
from app.agents.risk_analysis.schemas import RiskSeverity
from app.agents.shared.base_specialist import SpecializedResearchAgent
from app.agents.shared.data_access import load_evidence_map
from app.agents.shared.findings import ClaimType, build_finding
from app.core.orchestration_types import AgentExecutionStatus, AgentType
from app.llm.base import LLMProvider
from app.schemas.orchestration import (
    AgentInput,
    AgentOutput,
    EvidenceReference,
)


class RiskAnalysisAgent(SpecializedResearchAgent):
    """Combines upstream financial/market/economic outputs with deterministic risk rules."""

    prompt_version = RISK_ANALYSIS_PROMPT_VERSION

    def __init__(self, version: str = "1.0.0") -> None:
        self.spec = AgentSpec(
            agent_name="Risk Analysis Agent",
            agent_type=AgentType.RISK_ANALYSIS,
            version=version,
            description=(
                "Evaluates company, market, balance-sheet, and concentration risk factors."
            ),
            capabilities=("risk_assessment", "volatility_review", "credit_flags"),
            allowed_tool_names=("fetch_market_quote", "fetch_financial_statements"),
            default_timeout_seconds=30.0,
            max_retries=2,
            is_restricted_external_tools=False,
        )

    async def execute(
        self,
        agent_input: AgentInput,
        *,
        mcp_bridge: AgentMCPBridge | None = None,
        llm_provider: LLMProvider | None = None,
    ) -> AgentOutput:
        directive_out = await self.handle_test_directives(agent_input)
        if directive_out is not None:
            return directive_out

        tool_calls, _tool_payloads, evidence_refs, warnings = await self.invoke_mcp_requests(
            agent_input, mcp_bridge
        )
        evidence_refs.extend(self.collect_context_evidence_refs(agent_input))
        untrusted, q_warnings = self.scan_untrusted_query(agent_input)
        warnings.extend(q_warnings)

        # Pull validated domain outputs from succeeded upstream agents only.
        financial_domain: dict[str, Any] | None = None
        market_domain: dict[str, Any] | None = None
        economic_domain: dict[str, Any] | None = None
        portfolio_domain: dict[str, Any] | None = None
        collected_ev_ids: list[UUID] = list(agent_input.research_context.evidence_ids)
        collected_calc_ids: list[UUID] = list(agent_input.research_context.calculation_ids)

        for up in agent_input.upstream_outputs.values():
            if up.status not in (
                AgentExecutionStatus.SUCCEEDED,
                AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS,
            ):
                continue
            collected_ev_ids.extend(up.evidence_ids)
            collected_calc_ids.extend(up.calculation_ids)
            evidence_refs.extend(up.evidence_refs)
            if up.agent_type == str(AgentType.FINANCIAL_STATEMENT):
                financial_domain = up.domain_analysis or None
            elif up.agent_type == str(AgentType.MARKET_RESEARCH):
                market_domain = up.domain_analysis or None
            elif up.agent_type == str(AgentType.ECONOMIC_RESEARCH):
                economic_domain = up.domain_analysis or None
            elif up.agent_type == str(AgentType.PORTFOLIO_ANALYSIS):
                portfolio_domain = up.domain_analysis or None

        risk_fixture = dict(agent_input.input_parameters.get("risk_data") or {})
        risk_disclosures = list(risk_fixture.get("disclosures") or [])
        if financial_domain is None and risk_fixture.get("financial_domain"):
            financial_domain = dict(risk_fixture["financial_domain"])
        if market_domain is None and risk_fixture.get("market_domain"):
            market_domain = dict(risk_fixture["market_domain"])
        if economic_domain is None and risk_fixture.get("economic_domain"):
            economic_domain = dict(risk_fixture["economic_domain"])
        if portfolio_domain is None and risk_fixture.get("portfolio_domain"):
            portfolio_domain = dict(risk_fixture["portfolio_domain"])

        if mcp_bridge is not None and collected_ev_ids:
            ev_meta = await load_evidence_map(
                mcp_bridge.db,
                workspace_id=agent_input.workspace_id,
                evidence_ids=collected_ev_ids,
            )
            for eid, meta in ev_meta.items():
                evidence_refs.append(
                    EvidenceReference(
                        evidence_id=eid,
                        source_id=meta["source_id"],
                        reference_type="evidence",
                        description=meta["title"]
                        or f"{meta['provider_code']} {meta['evidence_type']}",
                        trust_tier=meta["trust_tier"],
                    )
                )

        ev_uuids = list(dict.fromkeys(collected_ev_ids))
        calc_uuids = list(dict.fromkeys(collected_calc_ids))

        report, analysis_warnings = analyze_risks(
            financial_domain=financial_domain,
            market_domain=market_domain,
            economic_domain=economic_domain,
            portfolio_domain=portfolio_domain,
            risk_disclosures=risk_disclosures,
            evidence_ids=[str(e) for e in ev_uuids],
            calculation_ids=[str(c) for c in calc_uuids],
        )
        warnings.extend(analysis_warnings)

        findings = []
        now_iso = datetime.now(tz=UTC).isoformat()
        overall_cls = report.overall_risk_assessment.get("classification")
        findings.append(
            build_finding(
                research_id=agent_input.run_id,
                agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                finding_category="risk_classification",
                title=f"Overall Risk Classification: {overall_cls}",
                claim=(
                    "Rule-based risk score="
                    f"{report.overall_risk_assessment.get('rule_score_1_to_4') or 'unavailable'} "
                    "(coverage="
                    f"{report.overall_risk_assessment.get('available_weight_coverage')}); "
                    f"financial={report.risk_severity.get('financial')}, "
                    f"market={report.risk_severity.get('market')}, "
                    f"macro={report.risk_severity.get('macroeconomic')}."
                ),
                claim_type=(
                    ClaimType.DERIVED_METRIC
                    if overall_cls != RiskSeverity.INSUFFICIENT_INFORMATION
                    else ClaimType.ASSUMPTION
                ),
                confidence=0.8
                if ev_uuids and overall_cls != RiskSeverity.INSUFFICIENT_INFORMATION
                else 0.45,
                evidence_refs=ev_uuids,
                calculation_refs=calc_uuids,
                retrieval_timestamp=now_iso,
                rationale=(
                    f"Deterministic rule set {report.overall_risk_assessment.get('rule_version')}."
                ),
                limitations=report.limitations[:2],
            )
        )
        for entry in report.risk_register[:4]:
            entry_ev = [UUID(x) for x in entry.evidence_ids] if entry.evidence_ids else ev_uuids
            entry_calc = (
                [UUID(x) for x in entry.calculation_ids] if entry.calculation_ids else calc_uuids
            )
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category=f"{entry.risk_category}_risk",
                    title=f"[{entry.severity}] {entry.risk_id}",
                    claim=entry.description,
                    claim_type=ClaimType.INTERPRETATION if entry_ev else ClaimType.UNVERIFIED_CLAIM,
                    confidence=0.76 if entry_ev else 0.4,
                    evidence_refs=entry_ev,
                    calculation_refs=entry_calc,
                    retrieval_timestamp=now_iso,
                    limitations=[entry.residual_uncertainty],
                )
            )

        summary = (
            f"Risk Analysis Agent classified overall risk as {overall_cls} "
            f"across {len(report.risk_register)} identified risk register item(s)."
        )
        llm_narrative, llm_usage = await self.maybe_invoke_llm_interpretation(
            agent_input,
            llm_provider=llm_provider,
            system_instructions=RISK_ANALYSIS_SYSTEM_PROMPT,
            user_payload={
                "overall": report.overall_risk_assessment,
                "critical_concerns": report.critical_concerns,
                "limitations": report.limitations,
            },
            prompt_version=self.prompt_version,
        )
        if llm_narrative is not None:
            summary = llm_narrative.summary
            report.assumptions.extend(llm_narrative.assumptions)
            report.limitations.extend(llm_narrative.limitations)
            report.unresolved_questions.extend(llm_narrative.unresolved_questions)

        report_dict = report.model_dump(mode="json")
        report_dict["evidence_references"] = [e.model_dump(mode="json") for e in evidence_refs]
        conf_score = (
            0.78
            if overall_cls != RiskSeverity.INSUFFICIENT_INFORMATION and ev_uuids
            else 0.55
            if overall_cls != RiskSeverity.INSUFFICIENT_INFORMATION
            else 0.35
        )
        return self.finalize_output(
            summary=summary,
            findings=findings,
            assumptions=report.assumptions,
            limitations=report.limitations,
            unresolved_questions=report.unresolved_questions,
            evidence_refs=evidence_refs,
            calculation_refs=calc_uuids,
            confidence_score=conf_score,
            confidence_rationale=(
                "Confidence reflects upstream evidence completeness across financial, market, "
                "business, regulatory, and macro risk pillars."
            ),
            domain_analysis=report_dict,
            tool_calls=tool_calls,
            llm_usage=llm_usage,
            warnings=warnings,
            extra_metadata={"untrusted_query_detected": untrusted},
        )
