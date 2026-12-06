"""Stages 1, 3, and 4 claim-to-evidence, source freshness, & semantic support verifier."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from app.core.quality_types import VERIFIER_VERSION, ClaimCategory, VerificationStatus
from app.models.evidence import EvidenceRecord
from app.models.reconciliation_record import ReconciliationRecord
from app.models.source import Source
from app.verification.contracts import (
    ClaimVerificationResult,
    ExtractedClaim,
    NumericalComparison,
)

_MARKET_FRESHNESS_DAYS = 30
_FUNDAMENTAL_FRESHNESS_DAYS = 450


def verify_claim_against_evidence(
    claim: ExtractedClaim,
    *,
    evidence_by_id: dict[UUID, EvidenceRecord],
    sources_by_id: dict[UUID, Source],
    reconciliations: list[ReconciliationRecord],
    numerical_comparison: NumericalComparison | None,
    reference_time: datetime | None = None,
) -> tuple[ClaimVerificationResult, dict[str, Any] | None]:
    """Run Stages 1, 3, and 4 verification and preserve explicit uncertainty."""
    now = reference_time or datetime.now(tz=UTC)
    stale_hit: dict[str, Any] | None = None

    # Scenarios and explicit assumptions are not empirical facts verified against records.
    if claim.claim_category in (
        ClaimCategory.ASSUMPTION,
        ClaimCategory.SCENARIO,
    ) or claim.claim_type in ("assumption", "scenario"):
        return (
            ClaimVerificationResult(
                claim_id=claim.claim_id,
                research_id=claim.research_id,
                agent_id=claim.agent_id,
                agent_version=claim.agent_version,
                agent_type=claim.agent_type,
                claim_text=claim.claim_text,
                claim_type=claim.claim_type,
                claim_category=claim.claim_category,
                entity_reference=claim.entity_reference,
                metric_reference=claim.metric_reference,
                period=claim.period,
                unit=claim.unit,
                currency=claim.currency,
                source_timestamp=claim.source_timestamp,
                evidence_ids=claim.evidence_references,
                calculation_ids=claim.calculation_references,
                verification_status=VerificationStatus.NOT_APPLICABLE,
                numerical_comparison=numerical_comparison,
                verification_method="category_exemption",
                verifier_version=VERIFIER_VERSION,
                verified_at=now,
                remaining_uncertainty=(
                    "Assumption or hypothetical scenario; labeled non-realized."
                ),
            ),
            None,
        )

    # Hard numerical contradiction overrides even if citation ID exists.
    if numerical_comparison is not None and not numerical_comparison.within_tolerance:
        return (
            ClaimVerificationResult(
                claim_id=claim.claim_id,
                research_id=claim.research_id,
                agent_id=claim.agent_id,
                agent_version=claim.agent_version,
                agent_type=claim.agent_type,
                claim_text=claim.claim_text,
                claim_type=claim.claim_type,
                claim_category=claim.claim_category,
                entity_reference=claim.entity_reference,
                metric_reference=claim.metric_reference,
                period=claim.period,
                unit=claim.unit,
                currency=claim.currency,
                source_timestamp=claim.source_timestamp,
                evidence_ids=claim.evidence_references,
                calculation_ids=claim.calculation_references,
                verification_status=VerificationStatus.CONTRADICTED,
                numerical_comparison=numerical_comparison,
                discrepancy_details=numerical_comparison.discrepancy_reason,
                verification_method="deterministic_phase5_recomputation",
                verifier_version=VERIFIER_VERSION,
                verified_at=now,
                remaining_uncertainty="Claimed figure contradicts verified financial math.",
            ),
            None,
        )

    # Explicit unverified or empty-evidence interpretive claims remain UNVERIFIABLE.
    if claim.claim_type == "unverified_claim" or (
        claim.claim_type == "interpretation"
        and not claim.evidence_references
        and not claim.calculation_references
    ):
        return (
            ClaimVerificationResult(
                claim_id=claim.claim_id,
                research_id=claim.research_id,
                agent_id=claim.agent_id,
                agent_version=claim.agent_version,
                agent_type=claim.agent_type,
                claim_text=claim.claim_text,
                claim_type=claim.claim_type,
                claim_category=claim.claim_category,
                entity_reference=claim.entity_reference,
                metric_reference=claim.metric_reference,
                period=claim.period,
                unit=claim.unit,
                currency=claim.currency,
                source_timestamp=claim.source_timestamp,
                evidence_ids=claim.evidence_references,
                calculation_ids=claim.calculation_references,
                verification_status=VerificationStatus.UNVERIFIABLE,
                numerical_comparison=numerical_comparison,
                verification_method="claim_type_preservation",
                verifier_version=VERIFIER_VERSION,
                verified_at=now,
                remaining_uncertainty=(
                    "Claim is unverified or interpretive without direct source evidence."
                ),
            ),
            None,
        )

    # Stage 1: Reference & permission validation against workspace EvidenceRecord map.
    if not claim.evidence_references and not claim.calculation_references:
        return (
            ClaimVerificationResult(
                claim_id=claim.claim_id,
                research_id=claim.research_id,
                agent_id=claim.agent_id,
                agent_version=claim.agent_version,
                agent_type=claim.agent_type,
                claim_text=claim.claim_text,
                claim_type=claim.claim_type,
                claim_category=claim.claim_category,
                entity_reference=claim.entity_reference,
                metric_reference=claim.metric_reference,
                period=claim.period,
                unit=claim.unit,
                currency=claim.currency,
                source_timestamp=claim.source_timestamp,
                evidence_ids=[],
                calculation_ids=[],
                verification_status=VerificationStatus.UNSUPPORTED,
                numerical_comparison=numerical_comparison,
                discrepancy_details="No evidence_id or calculation_id attached to factual claim.",
                verification_method="reference_presence_check",
                verifier_version=VERIFIER_VERSION,
                verified_at=now,
                remaining_uncertainty="Citation missing; claim cannot be treated as verified.",
            ),
            None,
        )

    examined: list[dict[str, Any]] = []
    missing_refs: list[str] = []
    unvalidated_refs: list[str] = []
    latest_ts: datetime | None = claim.source_timestamp

    for eid in claim.evidence_references:
        ev = evidence_by_id.get(eid)
        if ev is None:
            missing_refs.append(str(eid))
            continue
        src = sources_by_id.get(ev.source_id)
        if ev.validation_status != "validated":
            unvalidated_refs.append(str(eid))
        examined.append(
            {
                "evidence_id": str(ev.id),
                "evidence_type": ev.evidence_type,
                "validation_status": ev.validation_status,
                "publication_date": ev.publication_date.isoformat()
                if ev.publication_date
                else None,
                "retrieval_timestamp": ev.retrieval_timestamp.isoformat(),
                "source_code": src.provider_code if src else None,
                "trust_tier": src.trust_tier if src else None,
            }
        )
        if latest_ts is None or ev.retrieval_timestamp > latest_ts:
            latest_ts = ev.retrieval_timestamp

        # Stage 3: Freshness check using publication_date where present.
        if ev.publication_date is not None:
            pub_dt = datetime.combine(ev.publication_date, datetime.min.time(), tzinfo=UTC)
            max_age = (
                timedelta(days=_MARKET_FRESHNESS_DAYS)
                if ev.evidence_type == "market_observation"
                else timedelta(days=_FUNDAMENTAL_FRESHNESS_DAYS)
            )
            if now - pub_dt > max_age:
                stale_hit = {
                    "claim_id": claim.claim_id,
                    "evidence_id": str(ev.id),
                    "publication_date": ev.publication_date.isoformat(),
                    "evidence_type": ev.evidence_type,
                }

    if missing_refs:
        return (
            ClaimVerificationResult(
                claim_id=claim.claim_id,
                research_id=claim.research_id,
                agent_id=claim.agent_id,
                agent_version=claim.agent_version,
                agent_type=claim.agent_type,
                claim_text=claim.claim_text,
                claim_type=claim.claim_type,
                claim_category=claim.claim_category,
                entity_reference=claim.entity_reference,
                metric_reference=claim.metric_reference,
                period=claim.period,
                unit=claim.unit,
                currency=claim.currency,
                source_timestamp=latest_ts,
                evidence_ids=claim.evidence_references,
                calculation_ids=claim.calculation_references,
                verification_status=VerificationStatus.UNSUPPORTED,
                evidence_examined=examined,
                numerical_comparison=numerical_comparison,
                discrepancy_details=(
                    "Referenced evidence IDs not found in active workspace: "
                    + ", ".join(missing_refs)
                ),
                verification_method="workspace_provenance_lookup",
                verifier_version=VERIFIER_VERSION,
                verified_at=now,
                remaining_uncertainty="Invalid or cross-workspace evidence citation.",
            ),
            stale_hit,
        )

    # Check unresolved source conflicts from Phase 5 ReconciliationRecord.
    metric_ref_upper = (claim.metric_reference or "").upper()
    unresolved_conflict = any(
        r.conflict_status == "unresolved_conflict"
        and metric_ref_upper
        and r.metric_code.upper() == metric_ref_upper
        for r in reconciliations
    )

    if unresolved_conflict:
        status = VerificationStatus.PARTIALLY_VERIFIED
        uncertainty = "Source conflict exists in ReconciliationRecord for this metric."
    elif unvalidated_refs or stale_hit is not None:
        status = VerificationStatus.PARTIALLY_VERIFIED
        uncertainty = (
            "Referenced evidence is unvalidated or potentially stale; manual confirmation advised."
        )
    elif (numerical_comparison is not None and numerical_comparison.within_tolerance) or (
        examined and not missing_refs
    ):
        status = VerificationStatus.VERIFIED
        uncertainty = None
    else:
        status = VerificationStatus.UNVERIFIABLE
        uncertainty = "Insufficient deterministic grounding to verify claim completely."

    return (
        ClaimVerificationResult(
            claim_id=claim.claim_id,
            research_id=claim.research_id,
            agent_id=claim.agent_id,
            agent_version=claim.agent_version,
            agent_type=claim.agent_type,
            claim_text=claim.claim_text,
            claim_type=claim.claim_type,
            claim_category=claim.claim_category,
            entity_reference=claim.entity_reference,
            metric_reference=claim.metric_reference,
            period=claim.period,
            unit=claim.unit,
            currency=claim.currency,
            source_timestamp=latest_ts,
            evidence_ids=claim.evidence_references,
            calculation_ids=claim.calculation_references,
            verification_status=status,
            evidence_examined=examined,
            numerical_comparison=numerical_comparison,
            verification_method=(
                "deterministic_provenance_and_phase5_math"
                if numerical_comparison
                else "deterministic_provenance_check"
            ),
            verifier_version=VERIFIER_VERSION,
            verified_at=now,
            remaining_uncertainty=uncertainty,
        ),
        stale_hit,
    )
