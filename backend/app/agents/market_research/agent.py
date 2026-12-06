"""Specialized Market Research Agent integrated with Phase 4 MCP Gateway & Phase 3 DB."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.agents.base import AgentSpec
from app.agents.market_research.analysis import analyze_market_research
from app.agents.market_research.prompts import (
    MARKET_RESEARCH_PROMPT_VERSION,
    MARKET_RESEARCH_SYSTEM_PROMPT,
)
from app.agents.mcp_bridge import AgentMCPBridge
from app.agents.shared.base_specialist import SpecializedResearchAgent
from app.agents.shared.data_access import (
    load_company_and_securities,
    load_evidence_map,
    load_market_bars,
)
from app.agents.shared.findings import ClaimType, build_finding
from app.core.orchestration_types import AgentType
from app.llm.base import LLMProvider
from app.schemas.orchestration import (
    AgentInput,
    AgentOutput,
    EvidenceReference,
)


class MarketResearchAgent(SpecializedResearchAgent):
    """Analyzes company overview, industry trends, competitors, and market disclosures."""

    prompt_version = MARKET_RESEARCH_PROMPT_VERSION

    def __init__(self, version: str = "1.0.0") -> None:
        self.spec = AgentSpec(
            agent_name="Market Research Agent",
            agent_type=AgentType.MARKET_RESEARCH,
            version=version,
            description=(
                "Collects and structures company, industry, competitor, and market context."
            ),
            capabilities=("market_research", "company_overview", "market_data_lookup"),
            allowed_tool_names=(
                "fetch_market_quote",
                "fetch_company_profile",
                "fetch_price_history",
                "get_financial_quote",
            ),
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

        company_info: dict[str, Any] | None = None
        securities: list[dict[str, Any]] = []
        price_bars: list[dict[str, Any]] = []
        collected_ev_ids: list[UUID] = list(agent_input.research_context.evidence_ids)

        if mcp_bridge is not None:
            comp, sec_rows = await load_company_and_securities(
                mcp_bridge.db,
                workspace_id=agent_input.workspace_id,
                company_id=agent_input.research_context.target_company_id,
                tickers=agent_input.research_context.tickers,
            )
            if comp is not None:
                company_info = {
                    "company_id": str(comp.id),
                    "name": comp.name,
                    "legal_name": comp.legal_name,
                    "sector": comp.sector,
                    "industry": comp.industry,
                    "country": comp.country,
                    "description": comp.description,
                }
            for s in sec_rows:
                securities.append(
                    {
                        "security_id": str(s.id),
                        "ticker": s.ticker,
                        "exchange": s.exchange,
                        "currency": s.currency,
                        "security_type": s.security_type,
                    }
                )
            bars = await load_market_bars(
                mcp_bridge.db,
                workspace_id=agent_input.workspace_id,
                security_ids=[s.id for s in sec_rows],
            )
            for b in bars:
                if b.evidence_id:
                    collected_ev_ids.append(b.evidence_id)
                price_bars.append(
                    {
                        "observation_timestamp": b.observation_timestamp.isoformat(),
                        "close_price": str(b.close_price),
                        "adjusted_close": str(b.adjusted_close)
                        if b.adjusted_close is not None
                        else None,
                        "volume": str(b.volume) if b.volume is not None else None,
                        "currency": b.currency,
                        "evidence_id": str(b.evidence_id) if b.evidence_id else None,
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

        # Inline workspace-authorized fixture inputs (when provided in tests or direct context).
        market_fixture = dict(agent_input.input_parameters.get("market_data") or {})
        if market_fixture:
            if company_info is None and market_fixture.get("company_info"):
                company_info = dict(market_fixture["company_info"])
            price_bars.extend(market_fixture.get("price_bars") or [])
            disclosures = list(market_fixture.get("disclosures") or [])
            competitors = list(market_fixture.get("competitors") or [])
        else:
            disclosures = []
            competitors = []

        report, analysis_warnings = analyze_market_research(
            company_info=company_info,
            securities=securities,
            price_bars=price_bars,
            disclosures=disclosures,
            competitors=competitors,
            mcp_tool_payloads=tool_payloads,
        )
        warnings.extend(analysis_warnings)

        findings = []
        now_iso = datetime.now(tz=UTC).isoformat()
        ev_uuids = list(dict.fromkeys(collected_ev_ids))
        has_mcp_evidence = any(ref.mcp_execution_id is not None for ref in evidence_refs)

        stats = report.market_positioning.get("price_analytics") or {}
        if stats.get("total_return_pct") is not None:
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="market_price_trend",
                    title="Observed market return & volatility profile",
                    claim=(
                        f"Total return {stats['total_return_pct']}% across "
                        f"{stats['observation_count']} bars "
                        f"({stats.get('start_date')} to {stats.get('end_date')}); "
                        f"max drawdown={stats.get('max_drawdown_pct')}%, "
                        f"annualized vol={stats.get('annualized_volatility_pct') or 'unavailable'}."
                    ),
                    claim_type=ClaimType.OBSERVED_FACT if ev_uuids else ClaimType.DERIVED_METRIC,
                    confidence=0.8 if ev_uuids else 0.55,
                    evidence_refs=ev_uuids,
                    reporting_period=f"{stats.get('start_date')}..{stats.get('end_date')}",
                    retrieval_timestamp=now_iso,
                    limitations=list(stats.get("limitations") or []),
                )
            )

        if tool_payloads:
            q_info = report.market_positioning.get("mcp_quotes") or []
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="mcp_market_quote",
                    title="Authorized MCP market quote retrieved",
                    claim=f"Retrieved {len(tool_payloads)} MCP quote payload(s): {q_info}",
                    claim_type=ClaimType.OBSERVED_FACT if ev_uuids else ClaimType.INTERPRETATION,
                    confidence=0.78,
                    evidence_refs=ev_uuids,
                    retrieval_timestamp=now_iso,
                )
            )

        for dev in report.market_developments[:4]:
            dev_ev = [UUID(dev["evidence_id"])] if dev.get("evidence_id") else ev_uuids
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="market_disclosure",
                    title=str(dev.get("title") or "Market development"),
                    claim=str(dev["summary"]),
                    claim_type=ClaimType.OBSERVED_FACT if dev_ev else ClaimType.UNVERIFIED_CLAIM,
                    confidence=0.72 if not dev.get("is_stale") else 0.5,
                    evidence_refs=dev_ev,
                    source_publication_date=dev.get("publication_date"),
                    retrieval_timestamp=now_iso,
                    limitations=["Disclosure flagged as stale."] if dev.get("is_stale") else [],
                )
            )

        if not findings:
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="market_coverage",
                    title="Market data & disclosure coverage status",
                    claim=(
                        f"Evaluated market context for "
                        f"{company_info.get('name') if company_info else 'target'}; "
                        f"{len(report.unresolved_questions)} open data gap(s) documented."
                    ),
                    claim_type=ClaimType.ASSUMPTION,
                    confidence=0.45 if company_info else 0.3,
                    limitations=report.limitations,
                )
            )

        comp_label = company_info.get("name") if company_info else "target"
        summary = (
            f"Market Research Agent analyzed {comp_label} with {len(price_bars)} market bar(s), "
            f"{len(disclosures)} disclosure(s), and {len(tool_calls)} MCP tool call(s)."
        )
        llm_narrative, llm_usage = await self.maybe_invoke_llm_interpretation(
            agent_input,
            llm_provider=llm_provider,
            system_instructions=MARKET_RESEARCH_SYSTEM_PROMPT,
            user_payload={
                "company": company_info,
                "bullish": report.bullish_factors,
                "bearish": report.bearish_factors,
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
        report_dict["findings"] = [f.model_dump(mode="json") for f in findings]
        report_dict["evidence_references"] = [e.model_dump(mode="json") for e in evidence_refs]
        conf_score = (
            0.8
            if (ev_uuids or has_mcp_evidence) and (price_bars or disclosures or tool_calls)
            else 0.55
            if (price_bars or disclosures or company_info)
            else 0.35
        )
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
                "Confidence calibrated to verified source trust tiers, freshness, and disclosure "
                "coverage; not a calibrated statistical probability."
            ),
            domain_analysis=report_dict,
            tool_calls=tool_calls,
            llm_usage=llm_usage,
            warnings=warnings,
            extra_metadata={"untrusted_query_detected": untrusted},
        )
