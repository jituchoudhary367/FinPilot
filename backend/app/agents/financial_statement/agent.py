"""Specialized Financial Statement Agent consuming Phase 5 records and calculations."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.agents.base import AgentSpec
from app.agents.financial_statement.analysis import analyze_financial_statements
from app.agents.financial_statement.prompts import (
    FINANCIAL_STATEMENT_PROMPT_VERSION,
    FINANCIAL_STATEMENT_SYSTEM_PROMPT,
)
from app.agents.mcp_bridge import AgentMCPBridge
from app.agents.shared.base_specialist import SpecializedResearchAgent
from app.agents.shared.data_access import (
    load_company_and_securities,
    load_evidence_map,
    load_financial_bundle,
)
from app.agents.shared.findings import ClaimType, build_finding
from app.core.orchestration_types import AgentType
from app.llm.base import LLMProvider
from app.schemas.orchestration import (
    AgentInput,
    AgentOutput,
    EvidenceReference,
)


class FinancialStatementAgent(SpecializedResearchAgent):
    """Analyzes validated statements, ratios, trends, and earnings quality."""

    prompt_version = FINANCIAL_STATEMENT_PROMPT_VERSION

    def __init__(self, version: str = "1.0.0") -> None:
        self.spec = AgentSpec(
            agent_name="Financial Statement Agent",
            agent_type=AgentType.FINANCIAL_STATEMENT,
            version=version,
            description=(
                "Analyzes validated financial statements, Phase 5 ratios, trends, "
                "and earnings quality."
            ),
            capabilities=("financial_statements", "ratios", "cash_flow_review"),
            allowed_tool_names=("fetch_financial_statements", "fetch_company_filings"),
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
        _untrusted, q_warnings = self.scan_untrusted_query(agent_input)
        warnings.extend(q_warnings)

        statements: list[dict[str, Any]] = []
        metrics: list[dict[str, Any]] = []
        calculations: list[dict[str, Any]] = []
        reconciliations: list[dict[str, Any]] = []
        company_name: str | None = None
        collected_ev_ids: list[UUID] = list(agent_input.research_context.evidence_ids)
        collected_calc_ids: list[UUID] = list(agent_input.research_context.calculation_ids)

        if mcp_bridge is not None:
            comp, _secs = await load_company_and_securities(
                mcp_bridge.db,
                workspace_id=agent_input.workspace_id,
                company_id=agent_input.research_context.target_company_id,
                tickers=agent_input.research_context.tickers,
            )
            if comp is not None:
                company_name = comp.name
            bundle = await load_financial_bundle(
                mcp_bridge.db,
                workspace_id=agent_input.workspace_id,
                company_id=comp.id if comp else agent_input.research_context.target_company_id,
            )
            for s in bundle["statements"]:
                if s.evidence_id:
                    collected_ev_ids.append(s.evidence_id)
                statements.append(
                    {
                        "id": str(s.id),
                        "statement_type": s.statement_type,
                        "reporting_period_type": s.reporting_period_type,
                        "fiscal_year": s.fiscal_year,
                        "period_start": s.period_start.isoformat(),
                        "period_end": s.period_end.isoformat(),
                        "currency": s.currency,
                        "evidence_id": str(s.evidence_id) if s.evidence_id else None,
                    }
                )
            for m in bundle["metrics"]:
                if m.evidence_id:
                    collected_ev_ids.append(m.evidence_id)
                metrics.append(
                    {
                        "id": str(m.id),
                        "metric_code": m.metric_code,
                        "value": str(m.value),
                        "unit": m.unit,
                        "currency": m.currency,
                        "period_start": m.period_start.isoformat(),
                        "period_end": m.period_end.isoformat(),
                        "reporting_period_type": m.reporting_period_type,
                        "evidence_id": str(m.evidence_id) if m.evidence_id else None,
                    }
                )
            for c in bundle["calculations"]:
                collected_calc_ids.append(c.id)
                if c.evidence_id:
                    collected_ev_ids.append(c.evidence_id)
                calculations.append(
                    {
                        "id": str(c.id),
                        "metric_name": c.metric_name,
                        "formula": c.formula,
                        "formula_version": c.formula_version,
                        "status": c.status,
                        "output_value": str(c.output_value) if c.output_value is not None else None,
                        "output_unit": c.output_unit,
                        "currency": c.currency,
                    }
                )
            for r in bundle["reconciliations"]:
                reconciliations.append(
                    {
                        "id": str(r.id),
                        "metric_code": r.metric_code,
                        "period_key": r.period_key,
                        "conflict_status": r.conflict_status,
                        "rationale": r.rationale,
                    }
                )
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

        # Allow inline verified fixtures passed through input_parameters.
        fin_fixture = dict(agent_input.input_parameters.get("financial_data") or {})
        if fin_fixture:
            company_name = company_name or fin_fixture.get("company_name")
            statements.extend(fin_fixture.get("statements") or [])
            metrics.extend(fin_fixture.get("metrics") or [])
            calculations.extend(fin_fixture.get("calculations") or [])
            reconciliations.extend(fin_fixture.get("reconciliations") or [])

        report, analysis_warnings = analyze_financial_statements(
            company_name=company_name,
            statements=statements,
            metrics=metrics,
            persisted_calculations=calculations,
            reconciliations=reconciliations,
        )
        warnings.extend(analysis_warnings)

        findings = []
        now_iso = datetime.now(tz=UTC).isoformat()
        metric_uuids = [UUID(str(m["id"])) for m in metrics if m.get("id")]
        ev_uuids = list(dict.fromkeys(collected_ev_ids))
        calc_uuids = list(dict.fromkeys(collected_calc_ids))

        valid_ratios = [
            r for r in report.financial_ratios if r.status == "valid" and r.value is not None
        ]
        if valid_ratios:
            for ratio in valid_ratios[:5]:
                c_refs = [UUID(ratio.calculation_id)] if ratio.calculation_id else calc_uuids
                findings.append(
                    build_finding(
                        research_id=agent_input.run_id,
                        agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                        finding_category="financial_ratio",
                        title=f"{ratio.metric_name.replace('_', ' ').title()}",
                        claim=ratio.interpretation,
                        claim_type=ClaimType.DERIVED_METRIC,
                        confidence=0.85 if ev_uuids or c_refs else 0.7,
                        evidence_refs=ev_uuids,
                        metric_refs=metric_uuids,
                        calculation_refs=c_refs,
                        reporting_period=report.financial_overview.get("latest_period_end"),
                        retrieval_timestamp=now_iso,
                        rationale=f"Computed via {ratio.source_kind} ({ratio.formula}).",
                        limitations=report.limitations[:2],
                    )
                )
        if report.earnings_quality_observations:
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="earnings_quality",
                    title="Earnings quality & cash conversion review",
                    claim=" ".join(report.earnings_quality_observations),
                    claim_type=ClaimType.INTERPRETATION,
                    confidence=0.72 if ev_uuids else 0.55,
                    evidence_refs=ev_uuids,
                    metric_refs=metric_uuids,
                    reporting_period=report.financial_overview.get("latest_period_end"),
                    retrieval_timestamp=now_iso,
                )
            )
        if not findings:
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="financial_coverage",
                    title="Financial statement input availability",
                    claim=report.profitability_assessment,
                    claim_type=ClaimType.ASSUMPTION,
                    confidence=0.35,
                    limitations=report.limitations,
                )
            )

        summary = (
            f"Financial Statement Agent analyzed {len(metrics)} metrics and "
            f"{len(valid_ratios)} valid ratios" + (f" for {company_name}." if company_name else ".")
        )
        llm_narrative, llm_usage = await self.maybe_invoke_llm_interpretation(
            agent_input,
            llm_provider=llm_provider,
            system_instructions=FINANCIAL_STATEMENT_SYSTEM_PROMPT,
            user_payload={
                "company_name": company_name,
                "profitability": report.profitability_assessment,
                "liquidity": report.liquidity_assessment,
                "leverage": report.leverage_assessment,
                "trends": report.historical_trends,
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
        report_dict["financial_findings"] = [f.model_dump(mode="json") for f in findings]
        report_dict["evidence_references"] = [e.model_dump(mode="json") for e in evidence_refs]
        conf_score = 0.85 if (valid_ratios and ev_uuids) else 0.65 if valid_ratios else 0.35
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
                "Confidence reflects completeness of Phase 5 calculations and underlying "
                "source evidence; not a statistical probability."
            ),
            domain_analysis=report_dict,
            tool_calls=tool_calls,
            llm_usage=llm_usage,
            warnings=warnings,
            extra_metadata={"untrusted_query_detected": _untrusted},
        )
