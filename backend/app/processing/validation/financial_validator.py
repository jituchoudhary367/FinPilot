"""Layer B: Financial range, unit/currency compatibility, and price boundary validator."""

from decimal import Decimal

from app.core.processing_types import ProcessingDomain
from app.core.reference_data import MetricUnit
from app.schemas.processing import NormalizedFinancialObservation, ValidationIssue

_NON_NEGATIVE_METRICS = frozenset(
    {
        "REVENUE",
        "TOTAL_ASSETS",
        "CURRENT_ASSETS",
        "CURRENT_LIABILITIES",
        "CASH_AND_CASH_EQUIVALENTS",
        "INVENTORY",
        "SHARES_OUTSTANDING",
        "TOTAL_DEBT",
    }
)


def validate_financial_values(
    obs: NormalizedFinancialObservation,
) -> tuple[list[str], list[ValidationIssue]]:
    """Validate numeric plausibility, prohibited negative values, and unit/currency rules."""
    rules: list[str] = ["financial.numeric_bounds"]
    issues: list[ValidationIssue] = []

    if obs.domain in (ProcessingDomain.SEC_FINANCIALS, ProcessingDomain.FINANCIAL_STATEMENTS):
        val = obs.normalized_value
        code = obs.metric_mapping.canonical_metric_code if obs.metric_mapping else None
        if val is not None:
            if not val.is_finite():
                issues.append(
                    ValidationIssue(
                        rule="financial.numeric_bounds",
                        severity="error",
                        field="normalized_value",
                        message="Financial metric value is not finite",
                    )
                )
            elif code in _NON_NEGATIVE_METRICS and val < Decimal("0"):
                issues.append(
                    ValidationIssue(
                        rule="financial.non_negative_metric",
                        severity="error",
                        field="normalized_value",
                        message=f"Canonical metric '{code}' must not be negative ({val})",
                    )
                )
            rules.append("financial.non_negative_metric")

        if code == "EARNINGS_PER_SHARE" and obs.normalized_unit not in {
            MetricUnit.CURRENCY.value,
            MetricUnit.UNITS.value,
        }:
            issues.append(
                ValidationIssue(
                    rule="financial.unit_metric_compatibility",
                    severity="error",
                    field="normalized_unit",
                    message=(
                        f"EARNINGS_PER_SHARE cannot use incompatible unit '{obs.normalized_unit}'"
                    ),
                )
            )
            rules.append("financial.unit_metric_compatibility")

    elif obs.domain == ProcessingDomain.MARKET_DATA:
        rules.append("financial.market_price_bounds")
        for field_name, val in (
            ("open_price", obs.open_price),
            ("high_price", obs.high_price),
            ("low_price", obs.low_price),
            ("close_price", obs.close_price),
        ):
            if val is None or not val.is_finite() or val < Decimal("0"):
                issues.append(
                    ValidationIssue(
                        rule="financial.market_price_bounds",
                        severity="error",
                        field=field_name,
                        message=f"Market price '{field_name}' must be present and non-negative",
                    )
                )
        if obs.adjusted_close is not None and obs.adjusted_close < Decimal("0"):
            issues.append(
                ValidationIssue(
                    rule="financial.market_price_bounds",
                    severity="error",
                    field="adjusted_close",
                    message="adjusted_close must be non-negative",
                )
            )
        if obs.volume is not None and obs.volume < Decimal("0"):
            issues.append(
                ValidationIssue(
                    rule="financial.non_negative_volume",
                    severity="error",
                    field="volume",
                    message=f"Market volume cannot be negative ({obs.volume})",
                )
            )
        rules.append("financial.non_negative_volume")

    elif obs.domain == ProcessingDomain.ECONOMIC_DATA and (
        obs.normalized_value is None or not obs.normalized_value.is_finite()
    ):
        issues.append(
            ValidationIssue(
                rule="financial.numeric_bounds",
                severity="error",
                field="normalized_value",
                message="Economic indicator value must be finite",
            )
        )

    return rules, issues
