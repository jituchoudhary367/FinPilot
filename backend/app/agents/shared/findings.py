"""Standardized finding, claim-type, and evidence provenance helpers for all agents."""

from enum import StrEnum
from uuid import NAMESPACE_URL, UUID, uuid5

from app.schemas.orchestration import AgentFinding, EvidenceReference


class ClaimType(StrEnum):
    """Controlled classification separating observed facts from interpretations & assumptions."""

    OBSERVED_FACT = "observed_fact"
    DERIVED_METRIC = "derived_metric"
    INTERPRETATION = "interpretation"
    ASSUMPTION = "assumption"
    SCENARIO = "scenario"
    UNVERIFIED_CLAIM = "unverified_claim"


def build_finding(
    *,
    research_id: UUID,
    agent_id: str,
    finding_category: str,
    title: str,
    claim: str,
    claim_type: ClaimType,
    confidence: float,
    evidence_refs: list[UUID] | None = None,
    metric_refs: list[UUID] | None = None,
    calculation_refs: list[UUID] | None = None,
    reporting_period: str | None = None,
    source_publication_date: str | None = None,
    retrieval_timestamp: str | None = None,
    rationale: str | None = None,
    limitations: list[str] | None = None,
) -> AgentFinding:
    """Create a validated AgentFinding enforcing evidence rules per ClaimType."""
    ev_list = list(dict.fromkeys(evidence_refs or []))
    calc_list = list(dict.fromkeys(calculation_refs or []))
    met_list = list(dict.fromkeys(metric_refs or []))
    eff_claim_type = claim_type
    eff_confidence = confidence
    eff_limitations = list(limitations or [])

    if eff_claim_type == ClaimType.OBSERVED_FACT and not ev_list:
        # Without verifiable source evidence, downgrade rather than claiming an observed fact.
        eff_claim_type = ClaimType.UNVERIFIED_CLAIM
        eff_confidence = min(eff_confidence, 0.35)
        eff_limitations.append("Downgraded from observed_fact due to missing evidence references.")
    elif eff_claim_type == ClaimType.DERIVED_METRIC and not calc_list and not met_list:
        eff_claim_type = ClaimType.UNVERIFIED_CLAIM
        eff_confidence = min(eff_confidence, 0.4)
        eff_limitations.append("No calculation_refs or metric_refs recorded for derived metric.")

    finding_id = str(
        uuid5(
            NAMESPACE_URL,
            f"{research_id}:{agent_id}:{finding_category}:{title}:{claim[:80]}",
        )
    )
    return AgentFinding(
        finding_id=finding_id,
        research_id=research_id,
        agent_id=agent_id,
        title=title[:200],
        statement=claim[:2000],
        finding_type=finding_category[:48],
        claim_type=str(eff_claim_type),
        confidence=round(max(0.0, min(1.0, eff_confidence)), 4),
        evidence_refs=ev_list,
        metric_refs=met_list,
        calculation_refs=calc_list,
        reporting_period=reporting_period,
        source_publication_date=source_publication_date,
        retrieval_timestamp=retrieval_timestamp,
        rationale=rationale,
        limitations=eff_limitations,
    )


def dedupe_evidence_refs(refs: list[EvidenceReference]) -> list[EvidenceReference]:
    """Deduplicate EvidenceReference entries preserving earliest seen order."""
    seen: set[tuple[str | None, str | None, str | None, str]] = set()
    out: list[EvidenceReference] = []
    for ref in refs:
        key = (
            str(ref.evidence_id) if ref.evidence_id else None,
            str(ref.calculation_id) if ref.calculation_id else None,
            str(ref.mcp_execution_id) if ref.mcp_execution_id else None,
            ref.reference_type,
        )
        if key not in seen:
            seen.add(key)
            out.append(ref)
    return out
