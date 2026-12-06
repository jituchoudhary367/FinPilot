"""Stage 2 deterministic numerical verifier backed by Phase 5 calculations."""

from decimal import Decimal
from typing import Any
from uuid import UUID

from app.agents.financial_statement.analysis import _METRIC_TO_INPUT_ROLE
from app.agents.shared.analytics import evaluate_phase5_ratio
from app.models.calculation_record import CalculationRecord
from app.models.financial_metric import FinancialMetric
from app.processing.calculations.base import ObservationInput
from app.processing.calculations.calculation_registry import CALCULATION_REGISTRY
from app.verification.contracts import ExtractedClaim, NumericalComparison

_DEFAULT_REL_TOLERANCE = Decimal("0.02")
_ABS_ZERO_TOLERANCE = Decimal("0.0005")


def _build_latest_period_obs_map(
    metrics: list[FinancialMetric],
) -> dict[str, dict[str, ObservationInput]]:
    """Group FinancialMetrics by period_end ISO desc, keyed by Phase 5 input role."""
    by_period: dict[str, dict[str, ObservationInput]] = {}
    ordered = sorted(metrics, key=lambda m: (m.period_end, m.created_at), reverse=True)
    for m in ordered:
        pkey = f"{m.reporting_period_type}:{m.period_end.isoformat()}"
        bucket = by_period.setdefault(pkey, {})
        code = m.metric_code.upper()
        role = _METRIC_TO_INPUT_ROLE.get(code) or code.lower()
        if role in bucket:
            continue
        bucket[role] = ObservationInput(
            observation_id=m.id,
            role=role,
            metric_code=code,
            value=Decimal(m.value),
            unit=m.unit,
            currency=m.currency,
            reporting_period_type=m.reporting_period_type,
            period_start=m.period_start,
            period_end=m.period_end,
        )
    return by_period


def _within_tolerance(claimed: Decimal, expected: Decimal) -> tuple[bool, Decimal]:
    diff = abs(claimed - expected)
    if expected == Decimal("0"):
        return diff <= _ABS_ZERO_TOLERANCE, diff
    rel = diff / abs(expected)
    return (rel <= _DEFAULT_REL_TOLERANCE or diff <= _ABS_ZERO_TOLERANCE), rel


def verify_claim_numerically(
    claim: ExtractedClaim,
    *,
    calculations_by_id: dict[UUID, CalculationRecord],
    metrics: list[FinancialMetric],
    portfolio_holdings: list[dict[str, Any]] | None = None,
) -> NumericalComparison | None:
    """Verify a claim's numeric value against Phase 5 CalculationRecord or registry math."""
    if claim.claimed_value is None or not claim.metric_reference:
        return None

    metric_name = claim.metric_reference
    # Check portfolio HHI deterministically if portfolio holdings context with weights exists.
    if (
        metric_name == "portfolio_hhi"
        and portfolio_holdings
        and all("weight" in h for h in portfolio_holdings)
    ):
        weights = [Decimal(str(h.get("weight", "0"))) for h in portfolio_holdings]
        expected_hhi = sum((w * w for w in weights), Decimal("0"))
        ok, rel = _within_tolerance(claim.claimed_value, expected_hhi)
        return NumericalComparison(
            metric_name=metric_name,
            claimed_value=str(claim.claimed_value),
            expected_value=str(expected_hhi.quantize(Decimal("0.0001"))),
            unit="ratio",
            within_tolerance=ok,
            relative_diff=str(rel.quantize(Decimal("0.000001"))),
            formula_verified="sum(w_i^2)",
            discrepancy_reason=(
                None
                if ok
                else f"Claimed portfolio HHI {claim.claimed_value} != deterministic {expected_hhi}."
            ),
        )

    # First check explicit Phase 5 persisted CalculationRecord referenced by this claim.
    for calc_id in claim.calculation_references:
        rec = calculations_by_id.get(calc_id)
        if rec is None or rec.metric_name != metric_name:
            continue
        if rec.status != "valid" or rec.output_value is None:
            return NumericalComparison(
                metric_name=metric_name,
                claimed_value=str(claim.claimed_value),
                expected_value=None,
                unit=claim.unit,
                currency=rec.currency or claim.currency,
                period=claim.period,
                within_tolerance=False,
                formula_verified=rec.formula,
                discrepancy_reason=f"Referenced Phase 5 CalculationRecord status={rec.status}.",
            )
        expected = Decimal(rec.output_value)
        ok, rel = _within_tolerance(claim.claimed_value, expected)
        currency_mismatch = bool(claim.currency and rec.currency and claim.currency != rec.currency)
        discrepancy = None
        if currency_mismatch:
            discrepancy = f"Currency mismatch: claimed {claim.currency} vs Phase 5 {rec.currency}."
            ok = False
        elif not ok:
            discrepancy = (
                f"Claimed {metric_name}={claim.claimed_value} differs from Phase 5 "
                f"CalculationRecord value={expected}."
            )
        return NumericalComparison(
            metric_name=metric_name,
            claimed_value=str(claim.claimed_value),
            expected_value=str(expected),
            unit=claim.unit,
            currency=rec.currency or claim.currency,
            period=claim.period,
            within_tolerance=ok,
            relative_diff=str(rel.quantize(Decimal("0.000001"))),
            formula_verified=f"{rec.formula} ({rec.formula_version})",
            discrepancy_reason=discrepancy,
        )

    # Otherwise recompute deterministically from Phase 3 FinancialMetric via Phase 5 registry.
    if metric_name in CALCULATION_REGISTRY and metrics:
        by_period = _build_latest_period_obs_map(metrics)
        target_bucket = None
        if claim.period and claim.period in by_period:
            target_bucket = by_period[claim.period]
        elif claim.period:
            # Match date suffix e.g. '2025-12-31' inside 'annual:2025-12-31'
            for pkey, bucket in by_period.items():
                if pkey.endswith(claim.period):
                    target_bucket = bucket
                    break
        if target_bucket is None and by_period:
            target_bucket = next(iter(by_period.values()))

        if target_bucket is not None:
            # Explicitly distinguish TOTAL_DEBT vs TOTAL_LIABILITIES.
            if metric_name in ("debt_to_equity", "debt_to_assets") and (
                "total_debt" not in target_bucket and "total_liabilities" in target_bucket
            ):
                return NumericalComparison(
                    metric_name=metric_name,
                    claimed_value=str(claim.claimed_value),
                    expected_value=None,
                    unit=claim.unit,
                    currency=claim.currency,
                    period=claim.period,
                    within_tolerance=False,
                    discrepancy_reason=(
                        "TOTAL_DEBT unavailable; debt ratios cannot substitute TOTAL_LIABILITIES."
                    ),
                )
            result = evaluate_phase5_ratio(metric_name, target_bucket)
            if result is not None and result.status == "valid" and result.output_value is not None:
                expected = Decimal(result.output_value)
                ok, rel = _within_tolerance(claim.claimed_value, expected)
                return NumericalComparison(
                    metric_name=metric_name,
                    claimed_value=str(claim.claimed_value),
                    expected_value=str(expected),
                    unit=claim.unit,
                    currency=result.currency or claim.currency,
                    period=claim.period,
                    within_tolerance=ok,
                    relative_diff=str(rel.quantize(Decimal("0.000001"))),
                    formula_verified=f"{result.formula} ({result.formula_version})",
                    discrepancy_reason=(
                        None
                        if ok
                        else (
                            f"Claimed {metric_name}={claim.claimed_value} != recomputed {expected}."
                        )
                    ),
                )

    return None
