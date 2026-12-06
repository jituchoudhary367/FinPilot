"""Specialized Portfolio Analysis Agent integrated with Phase 3 & Phase 5 quantitative tools."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.agents.base import AgentSpec
from app.agents.mcp_bridge import AgentMCPBridge
from app.agents.portfolio_analysis.analysis import analyze_portfolio
from app.agents.portfolio_analysis.prompts import (
    PORTFOLIO_ANALYSIS_PROMPT_VERSION,
    PORTFOLIO_ANALYSIS_SYSTEM_PROMPT,
)
from app.agents.shared.base_specialist import SpecializedResearchAgent
from app.agents.shared.data_access import load_evidence_map, load_portfolio_bundle
from app.agents.shared.findings import ClaimType, build_finding
from app.core.orchestration_types import AgentType
from app.llm.base import LLMProvider
from app.schemas.orchestration import (
    AgentInput,
    AgentOutput,
    EvidenceReference,
)


class PortfolioAnalysisAgent(SpecializedResearchAgent):
    """Evaluates portfolio allocation, concentration, correlation, performance, and scenarios."""

    prompt_version = PORTFOLIO_ANALYSIS_PROMPT_VERSION

    def __init__(self, version: str = "1.0.0") -> None:
        self.spec = AgentSpec(
            agent_name="Portfolio Analysis Agent",
            agent_type=AgentType.PORTFOLIO_ANALYSIS,
            version=version,
            description=("Evaluates portfolio holdings, weights, exposures, and diversification."),
            capabilities=("portfolio_allocation", "exposure_analysis", "holdings_review"),
            allowed_tool_names=("fetch_market_quote", "get_financial_quote"),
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

        portfolio_name: str | None = None
        base_currency = "USD"
        holdings: list[dict[str, Any]] = []
        raw_histories: dict[str, list[dict[str, Any]]] = {}
        collected_ev_ids: list[UUID] = list(agent_input.research_context.evidence_ids)

        target_pid = agent_input.research_context.target_portfolio_id
        if mcp_bridge is not None and target_pid is not None:
            bundle = await load_portfolio_bundle(
                mcp_bridge.db,
                workspace_id=agent_input.workspace_id,
                portfolio_id=target_pid,
            )
            if bundle is not None:
                port = bundle["portfolio"]
                portfolio_name = port.name
                base_currency = port.base_currency
                secs = bundle["securities"]
                comps = bundle["companies"]
                bars_by_sec: dict[UUID, list[dict[str, Any]]] = {}
                for b in bundle["market_bars"]:
                    if b.evidence_id:
                        collected_ev_ids.append(b.evidence_id)
                    bars_by_sec.setdefault(b.security_id, []).append(
                        {
                            "observation_timestamp": b.observation_timestamp.isoformat(),
                            "close_price": str(b.close_price),
                            "adjusted_close": (
                                str(b.adjusted_close) if b.adjusted_close is not None else None
                            ),
                            "currency": b.currency,
                            "evidence_id": str(b.evidence_id) if b.evidence_id else None,
                        }
                    )
                for h in bundle["holdings"]:
                    sec = secs.get(h.security_id)
                    comp = comps.get(sec.company_id) if sec else None
                    ticker = sec.ticker if sec else str(h.security_id)[:8]
                    if h.security_id in bars_by_sec:
                        raw_histories[ticker] = bars_by_sec[h.security_id]
                    holdings.append(
                        {
                            "security_id": str(h.security_id),
                            "ticker": ticker,
                            "asset_class": sec.security_type if sec else "equity",
                            "sector": comp.sector if comp else "UNCLASSIFIED",
                            "country": comp.country if comp else "UNCLASSIFIED",
                            "currency": h.currency,
                            "quantity": str(h.quantity),
                            "average_purchase_price": (
                                str(h.average_purchase_price)
                                if h.average_purchase_price is not None
                                else None
                            ),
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

        port_fixture = dict(agent_input.input_parameters.get("portfolio_data") or {})
        inline_holdings = list(agent_input.input_parameters.get("portfolio_holdings") or [])
        benchmark: dict[str, Any] | None = None
        if port_fixture:
            portfolio_name = portfolio_name or port_fixture.get("portfolio_name")
            base_currency = str(port_fixture.get("base_currency") or base_currency)
            holdings.extend(port_fixture.get("holdings") or [])
            for k, v in (port_fixture.get("price_histories") or {}).items():
                raw_histories[str(k).upper()] = list(v)
            benchmark = port_fixture.get("benchmark")
        if inline_holdings:
            holdings.extend(inline_holdings)
        if benchmark is None and agent_input.input_parameters.get("benchmark"):
            benchmark = dict(agent_input.input_parameters["benchmark"])

        report, analysis_warnings = analyze_portfolio(
            portfolio_name=portfolio_name,
            base_currency=base_currency,
            holdings=holdings,
            raw_price_histories=raw_histories,
            benchmark=benchmark,
        )
        warnings.extend(analysis_warnings)

        findings = []
        now_iso = datetime.now(tz=UTC).isoformat()
        ev_uuids = list(dict.fromkeys(collected_ev_ids))
        if holdings:
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="portfolio_concentration",
                    title="Portfolio weight & concentration profile",
                    claim=(
                        f"Analyzed {len(holdings)} holdings "
                        f"(total_mv={report.portfolio_overview.get('total_market_value')}, "
                        f"HHI={report.concentration_analysis.get('hhi_concentration')}, "
                        "effective_positions="
                        f"{report.concentration_analysis.get('effective_positions')}). "
                        + report.diversification_assessment
                    ),
                    claim_type=ClaimType.DERIVED_METRIC if ev_uuids else ClaimType.INTERPRETATION,
                    confidence=0.8 if ev_uuids else 0.65,
                    evidence_refs=ev_uuids,
                    retrieval_timestamp=now_iso,
                    limitations=report.limitations[:2],
                )
            )
            if report.historical_performance.get("realized_return_pct") is not None:
                vol_pct = (
                    report.volatility_analysis.get("portfolio_annualized_volatility_pct")
                    or "unavailable"
                )
                findings.append(
                    build_finding(
                        research_id=agent_input.run_id,
                        agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                        finding_category="portfolio_performance",
                        title="Realized portfolio return & drawdown",
                        claim=(
                            "Realized weighted return="
                            f"{report.historical_performance['realized_return_pct']}%, "
                            "max_drawdown="
                            f"{report.drawdown_analysis.get('portfolio_max_drawdown_pct')}%, "
                            f"annualized_vol={vol_pct}."
                        ),
                        claim_type=ClaimType.OBSERVED_FACT
                        if ev_uuids
                        else ClaimType.DERIVED_METRIC,
                        confidence=0.78 if ev_uuids else 0.6,
                        evidence_refs=ev_uuids,
                        retrieval_timestamp=now_iso,
                    )
                )
        else:
            findings.append(
                build_finding(
                    research_id=agent_input.run_id,
                    agent_id=f"{self.spec.agent_type}:{self.spec.version}",
                    finding_category="portfolio_coverage",
                    title="Portfolio availability check",
                    claim=report.diversification_assessment,
                    claim_type=ClaimType.ASSUMPTION,
                    confidence=0.3,
                    limitations=report.limitations,
                )
            )

        summary = (
            f"Portfolio Analysis Agent evaluated {len(holdings)} position(s) "
            f"(HHI={report.concentration_analysis.get('hhi_concentration') or 'unavailable'})."
        )
        llm_narrative, llm_usage = await self.maybe_invoke_llm_interpretation(
            agent_input,
            llm_provider=llm_provider,
            system_instructions=PORTFOLIO_ANALYSIS_SYSTEM_PROMPT,
            user_payload={
                "overview": report.portfolio_overview,
                "concentration": report.concentration_analysis,
                "diversification": report.diversification_assessment,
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
        conf_score = 0.8 if (holdings and ev_uuids) else 0.65 if holdings else 0.35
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
                "Confidence reflects completeness of holding prices, overlapping return histories, "
                "and workspace provenance."
            ),
            domain_analysis=report_dict,
            tool_calls=tool_calls,
            llm_usage=llm_usage,
            warnings=warnings,
            extra_metadata={"untrusted_query_detected": untrusted},
        )
