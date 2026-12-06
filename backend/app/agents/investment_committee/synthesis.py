"""Critical evidence verification, contradiction detection, and balanced synthesis engine."""

from typing import Any
from uuid import UUID

from app.agents.investment_committee.schemas import (
    CommitteeClassification,
    InvestmentCommitteeReport,
)
from app.core.orchestration_types import AgentExecutionStatus, AgentType
from app.schemas.orchestration import UpstreamOutputSummary


def synthesize_committee_assessment(
    *,
    upstream_outputs: dict[str, UpstreamOutputSummary],
    explicit_evidence_ids: list[UUID],
    explicit_calculation_ids: list[UUID],
    validated_db_evidence_ids: set[UUID] | None = None,
) -> tuple[InvestmentCommitteeReport, list[str]]:
    """Synthesize validated upstream outputs while preserving conflicts and provenance gaps."""
    warnings: list[str] = []
    assumptions: list[str] = [
        "Overall classification reflects research evidence balance and completeness, not a "
        "guaranteed outcome or personalized buy/sell/hold recommendation.",
        "Multiple agents referencing identical evidence_id values are collapsed so duplicated "
        "citations do not inflate independent corroboration.",
    ]
    limitations: list[str] = []
    unresolved_questions: list[str] = []

    succeeded_statuses = {
        AgentExecutionStatus.SUCCEEDED,
        AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS,
    }
    valid_upstream: dict[str, UpstreamOutputSummary] = {}
    failed_or_incomplete: list[str] = []
    for key, summary_obj in upstream_outputs.items():
        if summary_obj.status in succeeded_statuses:
            valid_upstream[key] = summary_obj
        else:
            failed_or_incomplete.append(f"{key} (status={summary_obj.status})")

    if failed_or_incomplete:
        limitations.append(
            f"Excluded non-succeeded upstream output(s): {', '.join(failed_or_incomplete)}."
        )
        unresolved_questions.append(
            "Re-run or resolve failed/incomplete specialist stage(s): "
            f"{', '.join(failed_or_incomplete)}."
        )
    elif not valid_upstream:
        limitations.append("No upstream specialist outputs supplied for synthesis.")
        unresolved_questions.append(
            "Upstream specialist research outputs are required before synthesis can proceed."
        )

    # Track unique evidence citations & detect duplicated citations across agents.
    evidence_to_agents: dict[str, list[str]] = {}
    all_calc_ids: set[str] = {str(c) for c in explicit_calculation_ids}
    invalid_evidence_detected: list[str] = []

    for key, up in valid_upstream.items():
        up_ev_ids = {str(eid) for eid in up.evidence_ids}
        for ref in up.evidence_refs:
            if ref.evidence_id is not None:
                up_ev_ids.add(str(ref.evidence_id))
            if ref.calculation_id is not None:
                all_calc_ids.add(str(ref.calculation_id))
        for cid in up.calculation_ids:
            all_calc_ids.add(str(cid))
        for eid_str in up_ev_ids:
            evidence_to_agents.setdefault(eid_str, []).append(key)
            if (
                validated_db_evidence_ids is not None
                and UUID(eid_str) not in validated_db_evidence_ids
            ):
                invalid_evidence_detected.append(f"{eid_str} (from {key})")

    for eid in explicit_evidence_ids:
        evidence_to_agents.setdefault(str(eid), [])

    if invalid_evidence_detected:
        msg = "Unverified or out-of-workspace evidence references flagged: " + ", ".join(
            sorted(set(invalid_evidence_detected))
        )
        warnings.append(msg)
        limitations.append(msg)

    duplicate_citations = {
        eid: sorted(agents) for eid, agents in evidence_to_agents.items() if len(agents) > 1
    }
    if duplicate_citations:
        limitations.append(
            f"{len(duplicate_citations)} source evidence ID(s) were cited by multiple agents "
            "and deduplicated to avoid false independent corroboration."
        )

    # Extract domain reports per specialized agent type cleanly.
    def _domain_for(atype: AgentType) -> dict[str, Any] | None:
        for up in valid_upstream.values():
            if up.agent_type == str(atype) and up.domain_analysis:
                return up.domain_analysis
        return None

    fin_dom = _domain_for(AgentType.FINANCIAL_STATEMENT)
    mkt_dom = _domain_for(AgentType.MARKET_RESEARCH)
    risk_dom = _domain_for(AgentType.RISK_ANALYSIS)
    port_dom = _domain_for(AgentType.PORTFOLIO_ANALYSIS)
    econ_dom = _domain_for(AgentType.ECONOMIC_RESEARCH)

    bullish_case: list[str] = []
    bearish_case: list[str] = []
    neutral_case: list[str] = []
    agreements: list[str] = []
    conflicts: list[str] = []

    if mkt_dom:
        bullish_case.extend(str(x) for x in (mkt_dom.get("bullish_factors") or []))
        bearish_case.extend(str(x) for x in (mkt_dom.get("bearish_factors") or []))
        neutral_case.extend(str(x) for x in (mkt_dom.get("neutral_factors") or []))
        if not mkt_dom.get("bullish_factors") and not mkt_dom.get("bearish_factors"):
            neutral_case.append("Market Research supplied neutral/incomplete directional signals.")

    if fin_dom:
        bullish_case.extend(str(x) for x in (fin_dom.get("financial_strengths") or []))
        bearish_case.extend(str(x) for x in (fin_dom.get("financial_weaknesses") or []))
        for eq in fin_dom.get("earnings_quality_observations") or []:
            if "below" in str(eq).lower() or "unresolved" in str(eq).lower():
                bearish_case.append(str(eq))

    if risk_dom:
        overall_risk = (risk_dom.get("overall_risk_assessment") or {}).get("classification")
        bearish_case.extend(str(x) for x in (risk_dom.get("critical_concerns") or []))
        neutral_case.extend(str(x) for x in (risk_dom.get("risk_mitigations") or []))
        if overall_risk in ("HIGH", "CRITICAL"):
            bearish_case.append(f"Risk Analysis Agent rated overall risk as {overall_risk}.")
    else:
        overall_risk = None

    if econ_dom:
        bearish_case.extend(str(x) for x in (econ_dom.get("macroeconomic_risks") or []))

    # Detect agreements vs contradictions across specialists without forcing fake consensus.
    if mkt_dom and fin_dom:
        mkt_bull = len(mkt_dom.get("bullish_factors") or [])
        mkt_bear = len(mkt_dom.get("bearish_factors") or [])
        fin_str = len(fin_dom.get("financial_strengths") or [])
        fin_wk = len(fin_dom.get("financial_weaknesses") or [])
        if mkt_bull > mkt_bear and fin_str > fin_wk and overall_risk not in ("HIGH", "CRITICAL"):
            agreements.append(
                "Market Research and Financial Statement analyses both point toward "
                "constructive operating positioning."
            )
        if mkt_bull > 0 and (fin_wk > fin_str or overall_risk in ("HIGH", "CRITICAL")):
            conflicts.append(
                "Cross-agent conflict: Market Research notes positive market momentum "
                "while Financial/Risk analysis identifies elevated fragility or high risk."
            )
        if mkt_bear > mkt_bull and fin_str > fin_wk:
            conflicts.append(
                "Cross-agent conflict: Financial statement fundamentals show operational "
                "strength despite bearish market disclosures or drawdown."
            )

    if (
        fin_dom
        and risk_dom
        and any(
            "conflicting signals" in str(t).lower() for t in (risk_dom.get("risk_trends") or [])
        )
    ):
        conflicts.append(
            "Risk Analysis preserved internal cross-signal conflict between market "
            "positivity and risk concerns."
        )

    for up in valid_upstream.values():
        unresolved_questions.extend(up.unresolved_questions)
        limitations.extend(up.limitations[:2])

    # Deduplicate questions cleanly.
    unresolved_questions = list(dict.fromkeys(unresolved_questions))
    limitations = list(dict.fromkeys(limitations))

    # Valuation context: NEVER fabricate fair value / target price / expected return.
    pe_ratio = None
    if fin_dom:
        for r in fin_dom.get("financial_ratios") or []:
            if (
                isinstance(r, dict)
                and r.get("metric_name") == "price_to_earnings"
                and r.get("status") == "valid"
            ):
                pe_ratio = r
                break

    if pe_ratio is not None:
        valuation_context = {
            "status": "partial_verified_metrics_only",
            "verified_multiples": [pe_ratio],
            "fair_value_estimate": "unavailable",
            "target_price": "unavailable",
            "note": (
                "Only verified historical valuation multiples are included; no fair value, "
                "target price, or forward return forecast is generated."
            ),
        }
    else:
        valuation_context = {
            "status": "unavailable",
            "fair_value_estimate": "unavailable",
            "target_price": "unavailable",
            "note": (
                "Valuation cannot be reliably established: verified valuation inputs/models "
                "are unavailable."
            ),
        }

    # Research completeness assessment.
    has_fin = (
        fin_dom is not None
        and (fin_dom.get("financial_overview") or {}).get("status") != "unavailable"
    )
    has_mkt = mkt_dom is not None
    has_risk = risk_dom is not None and overall_risk != "INSUFFICIENT_INFORMATION"
    unique_evidence_count = len(evidence_to_agents)
    completeness_ratio = round(
        sum(1 for flag in (has_fin, has_mkt, has_risk, econ_dom is not None) if flag) / 4.0, 2
    )

    research_completeness = {
        "succeeded_agent_keys": sorted(valid_upstream.keys()),
        "failed_or_missing_agents": failed_or_incomplete,
        "has_financial_analysis": has_fin,
        "has_market_analysis": has_mkt,
        "has_risk_analysis": has_risk,
        "has_economic_context": econ_dom is not None,
        "has_portfolio_context": port_dom is not None,
        "unique_evidence_count": unique_evidence_count,
        "duplicate_citation_count": len(duplicate_citations),
        "calculation_count": len(all_calc_ids),
        "completeness_score": completeness_ratio,
    }

    # Determine conservative final research classification.
    if (
        not valid_upstream
        or (not has_fin and not has_mkt)
        or failed_or_incomplete
        or overall_risk == "INSUFFICIENT_INFORMATION"
        or (
            unique_evidence_count == 0
            and not all_calc_ids
            and not bullish_case
            and not bearish_case
        )
    ):
        classification = CommitteeClassification.INSUFFICIENT_INFORMATION
    elif conflicts or (bullish_case and bearish_case):
        classification = CommitteeClassification.MIXED
    elif overall_risk == "CRITICAL" or (bearish_case and not bullish_case):
        classification = CommitteeClassification.NEGATIVE
    elif bullish_case and not bearish_case and overall_risk in (None, "LOW", "MODERATE"):
        classification = CommitteeClassification.POSITIVE
    else:
        classification = CommitteeClassification.MIXED

    fin_assess = (
        f"Profitability: {fin_dom.get('profitability_assessment')}; "
        f"Liquidity: {fin_dom.get('liquidity_assessment')}; "
        f"Leverage: {fin_dom.get('leverage_assessment')}"
        if fin_dom
        else "Financial Statement analysis unavailable."
    )
    mkt_assess = (
        f"Company overview & positioning across {len(mkt_dom.get('market_developments') or [])} "
        f"disclosures; bullish={len(mkt_dom.get('bullish_factors') or [])}, "
        f"bearish={len(mkt_dom.get('bearish_factors') or [])}."
        if mkt_dom
        else "Market Research analysis unavailable."
    )
    risk_assess = (
        f"Overall risk classified as {overall_risk} with "
        f"{len(risk_dom.get('risk_register') or [])} register item(s)."
        if risk_dom
        else "Risk Analysis unavailable."
    )
    econ_ctx = (
        "Macro series evaluated="
        f"{((econ_dom.get('economic_overview') or {}).get('series_count', 0))}, "
        f"risks={len(econ_dom.get('macroeconomic_risks') or [])}."
        if econ_dom
        else "Economic Research not included or unavailable."
    )
    port_ctx = (
        str(port_dom.get("diversification_assessment") or "Portfolio context included.")
        if port_dom
        else "No portfolio holdings target in scope."
    )

    executive_assessment = (
        f"Investment Committee research classification: {classification}. "
        f"Synthesized {len(valid_upstream)} specialist agent output(s), "
        f"{unique_evidence_count} unique source "
        f"evidence link(s), and {len(conflicts)} cross-agent conflict(s). "
        f"Analytical completeness={completeness_ratio:.0%}; this is non-advisory "
        "research synthesis."
    )

    report = InvestmentCommitteeReport(
        executive_assessment=executive_assessment,
        research_completeness=research_completeness,
        investment_thesis={
            "supporting_arguments": bullish_case[:5],
            "opposing_arguments": bearish_case[:5],
            "key_risks": (risk_dom.get("critical_concerns") or []) if risk_dom else [],
        },
        bullish_case=bullish_case,
        bearish_case=bearish_case,
        neutral_case=neutral_case,
        financial_assessment=fin_assess,
        market_assessment=mkt_assess,
        risk_assessment=risk_assess,
        economic_context=econ_ctx,
        portfolio_context=port_ctx,
        valuation_context=valuation_context,
        cross_agent_agreements=agreements,
        cross_agent_conflicts=conflicts,
        unresolved_questions=unresolved_questions,
        key_assumptions=assumptions,
        limitations=limitations,
        overall_assessment={
            "classification": str(classification),
            "is_investment_advice": False,
            "disclaimer": (
                "Research classification only; not a personalized buy, sell, or hold instruction."
            ),
        },
    )
    return report, warnings
