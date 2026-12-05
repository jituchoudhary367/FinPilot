"""Conflict classification and restatement detection for competing financial metrics."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.core.processing_types import ReconciliationConflictStatus
from app.models.financial_metric import FinancialMetric
from app.processing.reconciliation.comparator import check_metric_comparability
from app.schemas.processing import NormalizedFinancialObservation

RECONCILIATION_RULE_VERSION = "2026.12.v1"


@dataclass
class ReconciliationDecision:
    """Result of comparing a validated observation against historical/competing values."""

    conflict_status: ReconciliationConflictStatus
    selected_observation_id: UUID | None
    compared_observation_ids: list[str]
    comparison_criteria: dict[str, Any]
    rationale: str


def evaluate_metric_conflict(
    *,
    candidate: NormalizedFinancialObservation,
    candidate_source_id: UUID,
    candidate_metric_id: UUID | None,
    existing_rows: list[FinancialMetric],
) -> ReconciliationDecision:
    """Compare candidate observation with prior observations without averaging or overwriting."""
    if not existing_rows:
        return ReconciliationDecision(
            conflict_status=ReconciliationConflictStatus.NO_CONFLICT,
            selected_observation_id=candidate_metric_id,
            compared_observation_ids=[str(candidate_metric_id)] if candidate_metric_id else [],
            comparison_criteria={"existing_count": 0},
            rationale="First validated observation recorded for this entity, metric, and period.",
        )

    comparable: list[FinancialMetric] = []
    incompatible_reasons: list[dict[str, Any]] = []
    compared_ids: list[str] = [str(row.id) for row in existing_rows]
    if candidate_metric_id is not None:
        compared_ids.append(str(candidate_metric_id))

    for row in existing_rows:
        is_comp, diffs = check_metric_comparability(candidate, row)
        if is_comp:
            comparable.append(row)
        else:
            incompatible_reasons.append({"existing_id": str(row.id), "mismatches": diffs})

    if not comparable:
        return ReconciliationDecision(
            conflict_status=ReconciliationConflictStatus.INCOMPATIBLE_COMPARISON,
            selected_observation_id=None,
            compared_observation_ids=compared_ids,
            comparison_criteria={"incompatible": incompatible_reasons},
            rationale=(
                "Candidate observation differs in reporting period, currency, or unit from "
                "prior records; cannot auto-compare without explicit transformation."
            ),
        )

    cand_val = candidate.normalized_value or Decimal("0")

    # Distinguish restated filings from the same source vs cross-source disagreements
    same_source = [r for r in comparable if r.source_id == candidate_source_id]
    if same_source:
        prior = same_source[0]
        if prior.value != cand_val:
            is_amendment = bool(candidate.form_type and "/A" in candidate.form_type.upper())
            pub_later = bool(candidate.publication_date and prior.created_at)
            if is_amendment or pub_later:
                return ReconciliationDecision(
                    conflict_status=ReconciliationConflictStatus.RESTATED,
                    selected_observation_id=candidate_metric_id or prior.id,
                    compared_observation_ids=compared_ids,
                    comparison_criteria={
                        "same_source_id": str(candidate_source_id),
                        "prior_observation_id": str(prior.id),
                        "prior_value": str(prior.value),
                        "new_value": str(cand_val),
                        "form_type": candidate.form_type,
                        "accession_number": candidate.accession_number,
                    },
                    rationale=(
                        f"Restatement detected from source {candidate_source_id}: "
                        f"prior value {prior.value} superseded by restated figure {cand_val} "
                        f"(form={candidate.form_type or 'unspecified'}); "
                        "historical value preserved."
                    ),
                )
        return ReconciliationDecision(
            conflict_status=ReconciliationConflictStatus.NO_CONFLICT,
            selected_observation_id=prior.id,
            compared_observation_ids=compared_ids,
            comparison_criteria={
                "same_source_id": str(candidate_source_id),
                "value": str(cand_val),
            },
            rationale="Repeated identical observation from the same source matches existing value.",
        )

    # Cross-source comparison: preserve BOTH; never average or pick Tier 1 blindly
    differing = [r for r in comparable if abs(r.value - cand_val) > Decimal("0.0001")]
    if not differing:
        return ReconciliationDecision(
            conflict_status=ReconciliationConflictStatus.NO_CONFLICT,
            selected_observation_id=candidate_metric_id or comparable[0].id,
            compared_observation_ids=compared_ids,
            comparison_criteria={
                "cross_source_agreement": True,
                "value": str(cand_val),
                "source_count": len(comparable) + 1,
            },
            rationale="Multiple independent sources agree on the exact normalized metric value.",
        )

    return ReconciliationDecision(
        conflict_status=ReconciliationConflictStatus.UNRESOLVED_CONFLICT,
        selected_observation_id=None,
        compared_observation_ids=compared_ids,
        comparison_criteria={
            "candidate_source_id": str(candidate_source_id),
            "candidate_value": str(cand_val),
            "conflicting_observations": [
                {
                    "observation_id": str(r.id),
                    "source_id": str(r.source_id),
                    "value": str(r.value),
                    "currency": r.currency,
                    "unit": r.unit,
                }
                for r in differing
            ],
        },
        rationale=(
            "Competing sources report differing figures for the same entity and reporting "
            "period. Both observations preserved without averaging; manual review required."
        ),
    )
