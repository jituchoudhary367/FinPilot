"""Strict observation comparability checks prior to conflict detection."""

from app.models.financial_metric import FinancialMetric
from app.schemas.processing import NormalizedFinancialObservation


def check_metric_comparability(
    candidate: NormalizedFinancialObservation,
    existing: FinancialMetric,
) -> tuple[bool, list[str]]:
    """Determine whether a candidate observation and stored FinancialMetric are comparable."""
    mismatches: list[str] = []
    if candidate.reporting_period_type != existing.reporting_period_type:
        mismatches.append(
            f"reporting_period_type ({candidate.reporting_period_type} vs "
            f"{existing.reporting_period_type})"
        )
    if (
        candidate.period_start != existing.period_start
        or candidate.period_end != existing.period_end
    ):
        mismatches.append(
            f"period_bounds ({candidate.period_start}..{candidate.period_end} vs "
            f"{existing.period_start}..{existing.period_end})"
        )
    if candidate.normalized_currency != existing.currency:
        mismatches.append(f"currency ({candidate.normalized_currency} vs {existing.currency})")
    if candidate.normalized_unit != existing.unit:
        mismatches.append(f"unit ({candidate.normalized_unit} vs {existing.unit})")
    return len(mismatches) == 0, mismatches
