"""Structured claim extractor parsing AgentOutput findings and domain payloads."""

from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from app.core.orchestration_types import AgentType
from app.core.quality_types import ClaimCategory
from app.schemas.orchestration import AgentOutput
from app.verification.contracts import ExtractedClaim


def _parse_decimal(raw: Any) -> Decimal | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return Decimal(str(raw).replace("%", "").replace(",", "").strip())
    except InvalidOperation:
        return None


def _parse_uuid(raw: Any) -> UUID | None:
    if raw is None:
        return None
    if isinstance(raw, UUID):
        return raw
    try:
        return UUID(str(raw))
    except (ValueError, TypeError):
        return None


def _map_finding_category(
    finding_category: str, agent_type: str, claim_type: str = ""
) -> ClaimCategory:
    ct = claim_type.lower()
    if ct == "assumption":
        return ClaimCategory.ASSUMPTION
    if ct == "scenario":
        return ClaimCategory.SCENARIO
    low = finding_category.lower()
    if "ratio" in low or "margin" in low or "metric" in low or "portfolio_performance" in low:
        return ClaimCategory.FINANCIAL_METRIC
    if "financial" in low or agent_type == str(AgentType.FINANCIAL_STATEMENT):
        return ClaimCategory.FINANCIAL_FACT
    if "economic" in low or "macro" in low or agent_type == str(AgentType.ECONOMIC_RESEARCH):
        return ClaimCategory.ECONOMIC_FACT
    if "risk" in low or agent_type == str(AgentType.RISK_ANALYSIS):
        return ClaimCategory.RISK_ASSESSMENT
    if "scenario" in low:
        return ClaimCategory.SCENARIO
    if "market" in low or agent_type == str(AgentType.MARKET_RESEARCH):
        return ClaimCategory.MARKET_FACT
    return ClaimCategory.BUSINESS_INTERPRETATION


def extract_claims_from_output(
    output: AgentOutput,
    *,
    research_id: UUID,
    entity_reference: str | None = None,
) -> list[ExtractedClaim]:
    """Extract normalized claim records from findings and domain_analysis blocks."""
    agent_type = str(output.agent_type)
    agent_id = f"{agent_type}:{output.agent_version}"
    claims: list[ExtractedClaim] = []

    for idx, finding in enumerate(output.findings):
        cid = finding.finding_id or f"{agent_type}-finding-{idx}"
        metric_ref = str(finding.metric_refs[0]) if finding.metric_refs else None
        claims.append(
            ExtractedClaim(
                claim_id=cid,
                research_id=research_id,
                agent_id=agent_id,
                agent_version=output.agent_version,
                agent_type=agent_type,
                claim_text=f"{finding.title}: {finding.statement}",
                claim_type=finding.claim_type,
                claim_category=_map_finding_category(
                    finding.finding_type, agent_type, finding.claim_type
                ),
                entity_reference=entity_reference,
                metric_reference=metric_ref,
                evidence_references=list(finding.evidence_refs),
                calculation_references=list(finding.calculation_refs),
                period=finding.reporting_period,
                source_timestamp=finding.retrieval_timestamp,
                metadata={"metric_refs": [str(m) for m in finding.metric_refs]},
            )
        )

    domain = output.domain_analysis or {}

    # Extract Financial Statement ratios so Phase 5 deterministic verifier checks every number.
    if agent_type == str(AgentType.FINANCIAL_STATEMENT):
        for ratio in domain.get("financial_ratios") or []:
            if not isinstance(ratio, dict):
                continue
            metric_name = str(ratio.get("metric_name") or "")
            raw_val = ratio.get("value")
            if not metric_name or raw_val is None or ratio.get("status") == "unavailable":
                continue
            calc_uuid = _parse_uuid(ratio.get("calculation_id"))
            period = None
            overview = domain.get("financial_overview") or {}
            if isinstance(overview, dict):
                period = overview.get("latest_period")
            ev_refs = [ref.evidence_id for ref in output.evidence_refs if ref.evidence_id]
            claims.append(
                ExtractedClaim(
                    claim_id=f"fs-ratio-{metric_name}",
                    research_id=research_id,
                    agent_id=agent_id,
                    agent_version=output.agent_version,
                    agent_type=agent_type,
                    claim_text=(
                        f"{metric_name}={raw_val} ({ratio.get('unit') or 'ratio'}) "
                        f"via {ratio.get('source_kind')}: {ratio.get('interpretation') or ''}"
                    ),
                    claim_type="derived_metric",
                    claim_category=ClaimCategory.FINANCIAL_METRIC,
                    entity_reference=entity_reference,
                    metric_reference=metric_name,
                    claimed_value=_parse_decimal(raw_val),
                    evidence_references=ev_refs,
                    calculation_references=[calc_uuid] if calc_uuid else [],
                    period=str(period) if period else None,
                    unit=str(ratio.get("unit")) if ratio.get("unit") else None,
                    currency=str(ratio.get("currency")) if ratio.get("currency") else None,
                    metadata={"source_kind": ratio.get("source_kind"), "ratio": ratio},
                )
            )

    # Extract Portfolio quantitative concentration & scenario claims.
    if agent_type == str(AgentType.PORTFOLIO_ANALYSIS):
        conc = domain.get("concentration_analysis") or {}
        hhi_val = conc.get("hhi_concentration") if isinstance(conc, dict) else None
        if isinstance(conc, dict) and hhi_val is not None:
            ev_refs = [ref.evidence_id for ref in output.evidence_refs if ref.evidence_id]
            claims.append(
                ExtractedClaim(
                    claim_id="portfolio-hhi",
                    research_id=research_id,
                    agent_id=agent_id,
                    agent_version=output.agent_version,
                    agent_type=agent_type,
                    claim_text=(
                        f"Portfolio HHI={hhi_val}, top_1_weight_pct={conc.get('top_1_weight_pct')}."
                    ),
                    claim_type="derived_metric",
                    claim_category=ClaimCategory.FINANCIAL_METRIC,
                    entity_reference=entity_reference,
                    metric_reference="portfolio_hhi",
                    claimed_value=_parse_decimal(hhi_val),
                    evidence_references=ev_refs,
                    metadata={"concentration_analysis": conc},
                )
            )

        for idx, scen in enumerate(domain.get("scenario_analysis") or []):
            if not isinstance(scen, dict):
                continue
            claims.append(
                ExtractedClaim(
                    claim_id=f"portfolio-scenario-{idx}",
                    research_id=research_id,
                    agent_id=agent_id,
                    agent_version=output.agent_version,
                    agent_type=agent_type,
                    claim_text=str(scen.get("scenario_name") or f"Scenario {idx}"),
                    claim_type="scenario",
                    claim_category=ClaimCategory.SCENARIO,
                    entity_reference=entity_reference,
                    metadata={"scenario": scen},
                )
            )

    # Extract explicit assumptions so they remain tracked cleanly without false verification.
    for idx, assumption in enumerate(output.assumptions):
        claims.append(
            ExtractedClaim(
                claim_id=f"{agent_type}-assumption-{idx}",
                research_id=research_id,
                agent_id=agent_id,
                agent_version=output.agent_version,
                agent_type=agent_type,
                claim_text=assumption,
                claim_type="assumption",
                claim_category=ClaimCategory.ASSUMPTION,
                entity_reference=entity_reference,
            )
        )

    return claims
