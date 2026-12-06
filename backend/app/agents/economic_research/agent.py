"""Specialized Economic Research Agent integrated with Phase 3 & Phase 4 sources."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.agents.base import AgentSpec
from app.agents.economic_research.analysis import analyze_economic_environment
from app.agents.economic_research.prompts import (
    ECONOMIC_RESEARCH_PROMPT_VERSION,
    ECONOMIC_RESEARCH_SYSTEM_PROMPT,
)
from app.agents.mcp_bridge import AgentMCPBridge
from app.agents.shared.base_specialist import SpecializedResearchAgent
from app.agents.shared.data_access import (
    load_company_and_securities,
    load_economic_indicators,
    load_evidence_map,
)
from app.agents.shared.findings import ClaimType, build_finding
from app.core.orchestration_types import AgentType
from app.llm.base import LLMProvider
from app.schemas.orchestration import (
    AgentInput,
    AgentOutput,
    EvidenceReference,
)


class EconomicResearchAgent(SpecializedResearchAgent):
    """Evaluates macroeconomic indicators, policy regimes, revisions, and scenarios."""

    prompt_version = ECONOMIC_RESEARCH_PROMPT_VERSION

    def __init__(self, version: str = "1.0.0") -> None:
        self.spec = AgentSpec(
            agent_name="Economic Research Agent",
            agent_type=AgentType.ECONOMIC_RESEARCH,
            version=version,
            description=(
                "Evaluates macroeconomic indicators, rates, inflation, and policy regimes."
            ),
            capabilities=("macro_research", "rates_and_inflation", "regime_context"),
            allowed_tool_names=("fetch_economic_indicator", "get_macro_series"),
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

        tool_calls, tool_payloads, evidence_refs, warnings = await self.invoke_mcp_requests(
            agent_input, mcp_bridge
        )
        evidence_refs.extend(self.collect_context_evidence_refs(agent_input))
        untrusted, q_warnings = self.scan_untrusted_query(agent_input)
        warnings.extend(q_warnings)

        indicators: list[dict[str, Any]] = []
        target_geo: str | None = None
        target_sector: str | None = None
        collected_ev_ids: list[UUID] = list(agent_input.research_context.evidence_ids)

        if mcp_bridge is not None:
            comp, _secs = await load_company_and_securities(
                mcp_bridge.db,
                workspace_id=agent_input.workspace_id,
                company_id=agent_input.research_context.target_company_id,
                tickers=agent_input.research_context.tickers,
            )
            if comp is not None:
                target_geo = comp.country
                target_sector = comp.sector
            rows = await load_economic_indicators(
                mcp_bridge.db, workspace_id=agent_input.workspace_id
            )
            for row in rows:
                if row.evidence_id:
                    collected_ev_ids.append(row.evidence_id)
                indicators.append(
                    {
                        "id": str(row.id),
                        "indicator_code": row.indicator_code,
                        "indicator_name": row.indicator_name,
                        "country_code": row.country_code,
                        "geographic_scope": row.geographic_scope,
                        "observation_period": row.observation_period,
                        "value": str(row.value),
                        "unit": row.unit,
                        "frequency": row.frequency,
                        "publication_date": (
                            row.publication_date.isoformat() if row.publication_date else None
                        ),
                        "revision_number": row.revision_number,
                        "evidence_id": str(row.evidence_id) if row.evidence_id else None,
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

        # Normalize macro series returned by MCP gateway if present.
        for tp in tool_payloads:
            res = tp.get("result")
            if isinstance(res, dict) and "series_id" in res and "value" in res:
                indicators.append(
                    {
                        "indicator_code": str(res["series_id"]),
                        "indicator_name": str(res["series_id"]),
                        "geographic_scope": "country",
                        "country_code": res.get("country_code") or "US",
                        "observation_period": str(res.get("period") or "latest"),
                        "value": str(res["value"]),
                        "unit": str(res.get("unit") or "percent"),
                        "revision_number": 1,
                    }
                )

        econ_fixture = dict(agent_input.input_parameters.get("economic_data") or {})
        policy_notes: list[dict[str, Any]] = []
        forecasts: list[dict[str, Any]] = []
        if econ_fixture:
            target_geo = target_geo or econ_fixture.get("target_geography")
            target_sector = target_sector or econ_fixture.get("target_sector")
            indicators.extend(econ_fixture.get("indicators") or [])
            policy_notes.extend(econ_fixture.get("policy_notes") or [])
            forecasts.extend(econ_fixture.get("forecasts") or [])

        report, analysis_warnings = analyze_economic_environment(
            indicators=indicators,
            target_geography=target_geo,
            target_sector=target_sector,
            policy_notes=policy_notes,
            forecasts=forecasts,
        )
        warnings.extend(analysis_warnings)

        findings = []
        now_iso = datetime.now(tz=UTC).isoformat()
        ev_uuids = list(dict.fromkeys(collected_ev_ids))
        for ind in report.economic_indicators[:5]:
            ind_ev = [UUID(ind["evidence_id"])] if ind.get("evidence_id") else ev_uuids
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="macro_indicator",
                    title=f"{ind['indicator_code']} ({ind['observation_period']})",
                    claim=(
                        f"{ind['indicator_name']} observed at {ind['value']} {ind['unit']} "
                        f"[{ind.get('measure_basis')}, rev={ind['revision_number']}, "
                        f"scope={ind.get('country_code') or ind['geographic_scope']}]"
                        + (f", prelim={ind['is_preliminary']}" if ind.get("is_preliminary") else "")
                    ),
                    claim_type=ClaimType.OBSERVED_FACT if ind_ev else ClaimType.UNVERIFIED_CLAIM,
                    confidence=0.82 if ind_ev and not ind.get("is_preliminary") else 0.55,
                    evidence_refs=ind_ev,
                    reporting_period=str(ind["observation_period"]),
                    source_publication_date=ind.get("publication_date"),
                    retrieval_timestamp=now_iso,
                )
            )
        if not findings:
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="macro_coverage",
                    title="Macroeconomic indicator coverage",
                    claim="No macroeconomic observations recorded in workspace.",
                    claim_type=ClaimType.ASSUMPTION,
                    confidence=0.3,
                    limitations=report.limitations,
                )
            )

        summary = (
            f"Economic Research Agent evaluated {len(report.economic_indicators)} macro series "
            f"across {len(report.economic_overview.get('geographies_observed') or [])} "
            "geography scope(s)."
        )
        llm_narrative, llm_usage = await self.maybe_invoke_llm_interpretation(
            agent_input,
            llm_provider=llm_provider,
            system_instructions=ECONOMIC_RESEARCH_SYSTEM_PROMPT,
            user_payload={
                "overview": report.economic_overview,
                "indicators": report.economic_indicators[:6],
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
        conf_score = 0.8 if (indicators and ev_uuids) else 0.55 if indicators else 0.35
        return self.finalize_output(
            summary=summary,
            findings=findings,
            assumptions=report.assumptions,
            limitations=report.limitations,
            unresolved_questions=report.unresolved_questions,
            evidence_refs=evidence_refs,
            calculation_refs=list(agent_input.research_context.calculation_ids),
            confidence_score=conf_score,
            confidence_rationale=(
                "Confidence calibrated to indicator observation metadata, revision status, "
                "geographic match, and source evidence."
            ),
            domain_analysis=report_dict,
            tool_calls=tool_calls,
            llm_usage=llm_usage,
            warnings=warnings,
            extra_metadata={"untrusted_query_detected": untrusted},
        )
