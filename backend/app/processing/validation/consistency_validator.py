"""Layer D: Cross-field accounting and market OHLC consistency validator."""

from decimal import Decimal

from app.core.processing_types import ProcessingDomain
from app.schemas.processing import NormalizedFinancialObservation, ValidationIssue


def validate_cross_field_consistency(
    obs: NormalizedFinancialObservation,
    batch_observations: list[NormalizedFinancialObservation],
) -> tuple[list[str], list[ValidationIssue]]:
    """Verify OHLC bounds and accounting identities across comparable period metrics."""
    rules: list[str] = []
    issues: list[ValidationIssue] = []

    if obs.domain == ProcessingDomain.MARKET_DATA:
        rules.append("consistency.ohlc_bounds")
        o, h, low_p, c = obs.open_price, obs.high_price, obs.low_price, obs.close_price
        if (
            o is not None
            and h is not None
            and low_p is not None
            and c is not None
            and (low_p > h or low_p > o or o > h or low_p > c or c > h)
        ):
            issues.append(
                ValidationIssue(
                    rule="consistency.ohlc_bounds",
                    severity="error",
                    field="high_price",
                    message=(f"Invalid OHLC bounds: low={low_p}, open={o}, close={c}, high={h}"),
                )
            )
        return rules, issues

    if obs.domain not in (
        ProcessingDomain.SEC_FINANCIALS,
        ProcessingDomain.FINANCIAL_STATEMENTS,
    ):
        return rules, issues

    # Group normalized values for identical reporting period & currency within batch
    period_vals: dict[str, Decimal] = {}
    for item in batch_observations:
        if (
            item.period_start == obs.period_start
            and item.period_end == obs.period_end
            and item.reporting_period_type == obs.reporting_period_type
            and item.normalized_currency == obs.normalized_currency
            and item.metric_mapping
            and item.metric_mapping.canonical_metric_code
            and item.normalized_value is not None
        ):
            period_vals[item.metric_mapping.canonical_metric_code] = item.normalized_value

    # Check Assets = Liabilities + Equity within rounding / reporting tolerance
    if all(k in period_vals for k in ("TOTAL_ASSETS", "TOTAL_LIABILITIES", "SHAREHOLDERS_EQUITY")):
        rules.append("consistency.accounting_identity")
        assets = period_vals["TOTAL_ASSETS"]
        liab_eq = period_vals["TOTAL_LIABILITIES"] + period_vals["SHAREHOLDERS_EQUITY"]
        diff = abs(assets - liab_eq)
        tol = max(Decimal("1.0"), abs(assets) * Decimal("0.02"))
        severe_tol = max(Decimal("10.0"), abs(assets) * Decimal("0.20"))
        if diff > severe_tol:
            issues.append(
                ValidationIssue(
                    rule="consistency.accounting_identity",
                    severity="error",
                    field="TOTAL_ASSETS",
                    message=(
                        f"Balance sheet identity mismatch ({assets} vs L+E={liab_eq}) "
                        "exceeds 20% severity threshold"
                    ),
                )
            )
        elif diff > tol:
            issues.append(
                ValidationIssue(
                    rule="consistency.accounting_identity",
                    severity="warning",
                    field="TOTAL_ASSETS",
                    message=(
                        f"Balance sheet difference ({assets} vs L+E={liab_eq}) exceeds 2% "
                        "rounding tolerance; may reflect minority interest or presentation nuance"
                    ),
                )
            )

    # Check Gross Profit = Revenue - Cost of Revenue
    if all(k in period_vals for k in ("REVENUE", "COST_OF_REVENUE", "GROSS_PROFIT")):
        rules.append("consistency.gross_profit_identity")
        rev = period_vals["REVENUE"]
        expected_gp = rev - abs(period_vals["COST_OF_REVENUE"])
        reported_gp = period_vals["GROSS_PROFIT"]
        diff = abs(reported_gp - expected_gp)
        tol = max(Decimal("1.0"), abs(rev) * Decimal("0.02"))
        if diff > tol:
            issues.append(
                ValidationIssue(
                    rule="consistency.gross_profit_identity",
                    severity="warning",
                    field="GROSS_PROFIT",
                    message=(
                        f"Reported Gross Profit ({reported_gp}) differs from Revenue - Cost of "
                        f"Revenue ({expected_gp}); verify sign/definition conventions"
                    ),
                )
            )

    return rules, issues
