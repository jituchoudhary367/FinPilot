"""Pure Decimal implementations of documented financial analysis formulas."""

from decimal import Decimal

from app.core.processing_types import CalculationStatus
from app.core.reference_data import MetricUnit
from app.processing.calculations.base import (
    CalculationResultSpec,
    ObservationInput,
    check_same_period_and_currency,
    quantize_decimal,
)

FORMULA_VERSION = "2026.12.v1"


def _fail(
    metric_name: str,
    formula: str,
    status: CalculationStatus,
    message: str,
    *,
    currency: str | None = None,
) -> CalculationResultSpec:
    return CalculationResultSpec(
        metric_name=metric_name,
        formula=formula,
        formula_version=FORMULA_VERSION,
        status=status,
        currency=currency,
        error_message=message,
    )


def _require_inputs(
    inputs: dict[str, ObservationInput], required: tuple[str, ...], metric_name: str, formula: str
) -> CalculationResultSpec | None:
    missing = [key for key in required if key not in inputs]
    if missing:
        return _fail(
            metric_name,
            formula,
            CalculationStatus.UNAVAILABLE,
            f"Missing required validated inputs: {', '.join(missing)}",
        )
    return None


def calc_percentage_ratio(
    metric_name: str,
    numerator_key: str,
    denominator_key: str,
    formula: str,
    inputs: dict[str, ObservationInput],
) -> CalculationResultSpec:
    """Compute (numerator / denominator) * 100 enforcing currency, unit, and period match."""
    miss = _require_inputs(inputs, (numerator_key, denominator_key), metric_name, formula)
    if miss is not None:
        return miss
    num = inputs[numerator_key]
    den = inputs[denominator_key]
    err_status, ccy, err_msg = check_same_period_and_currency([num, den])
    if err_status is not None:
        return _fail(
            metric_name, formula, err_status, err_msg or "Incompatible inputs", currency=ccy
        )
    if den.value == Decimal("0"):
        return _fail(
            metric_name,
            formula,
            CalculationStatus.ZERO_DENOMINATOR,
            f"Denominator '{denominator_key}' is zero",
            currency=ccy,
        )
    if den.value < Decimal("0"):
        return _fail(
            metric_name,
            formula,
            CalculationStatus.INVALID_INPUT,
            f"Denominator '{denominator_key}' cannot be negative ({den.value})",
            currency=ccy,
        )
    out = quantize_decimal((num.value / den.value) * Decimal("100"))
    return CalculationResultSpec(
        metric_name=metric_name,
        formula=formula,
        formula_version=FORMULA_VERSION,
        status=CalculationStatus.VALID,
        output_value=out,
        output_unit=MetricUnit.PERCENT.value,
        currency=ccy,
    )


def calc_simple_ratio(
    metric_name: str,
    numerator_key: str,
    denominator_key: str,
    formula: str,
    inputs: dict[str, ObservationInput],
    *,
    allow_negative_denominator: bool = False,
) -> CalculationResultSpec:
    """Compute (numerator / denominator) enforcing identical reporting periods and currency."""
    miss = _require_inputs(inputs, (numerator_key, denominator_key), metric_name, formula)
    if miss is not None:
        return miss
    num = inputs[numerator_key]
    den = inputs[denominator_key]
    err_status, ccy, err_msg = check_same_period_and_currency([num, den])
    if err_status is not None:
        return _fail(
            metric_name, formula, err_status, err_msg or "Incompatible inputs", currency=ccy
        )
    if den.value == Decimal("0"):
        return _fail(
            metric_name,
            formula,
            CalculationStatus.ZERO_DENOMINATOR,
            f"Denominator '{denominator_key}' is zero",
            currency=ccy,
        )
    if not allow_negative_denominator and den.value < Decimal("0"):
        return _fail(
            metric_name,
            formula,
            CalculationStatus.INVALID_INPUT,
            f"Denominator '{denominator_key}' cannot be negative ({den.value})",
            currency=ccy,
        )
    warnings: list[str] = []
    if den.value < Decimal("0"):
        warnings.append(f"Denominator '{denominator_key}' is negative ({den.value})")
    out = quantize_decimal(num.value / den.value)
    return CalculationResultSpec(
        metric_name=metric_name,
        formula=formula,
        formula_version=FORMULA_VERSION,
        status=CalculationStatus.VALID,
        output_value=out,
        output_unit=MetricUnit.RATIO.value,
        currency=ccy,
        warnings=warnings,
    )


def calc_quick_ratio(
    inputs: dict[str, ObservationInput], *, variant: str = "standard"
) -> CalculationResultSpec:
    """Compute Quick Ratio = (CA - Inventory - Prepaid) / Current Liabilities."""
    formula = (
        "(Current Assets - Inventory - Prepaid Expenses) / Current Liabilities"
        if variant == "standard"
        else "(Current Assets - Inventory) / Current Liabilities"
    )
    required = (
        ("current_assets", "inventory", "prepaid_expenses", "current_liabilities")
        if variant == "standard"
        else ("current_assets", "inventory", "current_liabilities")
    )
    miss = _require_inputs(inputs, required, "quick_ratio", formula)
    if miss is not None:
        return miss

    obs_list = [inputs[k] for k in required]
    err_status, ccy, err_msg = check_same_period_and_currency(obs_list)
    if err_status is not None:
        return _fail(
            "quick_ratio", formula, err_status, err_msg or "Incompatible inputs", currency=ccy
        )

    cl = inputs["current_liabilities"]
    if cl.value == Decimal("0"):
        return _fail(
            "quick_ratio",
            formula,
            CalculationStatus.ZERO_DENOMINATOR,
            "Current Liabilities denominator is zero",
            currency=ccy,
        )
    if cl.value < Decimal("0"):
        return _fail(
            "quick_ratio",
            formula,
            CalculationStatus.INVALID_INPUT,
            f"Current Liabilities cannot be negative ({cl.value})",
            currency=ccy,
        )
    prepaid = inputs["prepaid_expenses"].value if "prepaid_expenses" in inputs else Decimal("0")
    numerator = inputs["current_assets"].value - inputs["inventory"].value - prepaid
    out = quantize_decimal(numerator / cl.value)
    return CalculationResultSpec(
        metric_name="quick_ratio",
        formula=formula,
        formula_version=FORMULA_VERSION,
        status=CalculationStatus.VALID,
        output_value=out,
        output_unit=MetricUnit.RATIO.value,
        currency=ccy,
    )


def calc_average_balance_metric(
    metric_name: str,
    flow_key: str,
    opening_key: str,
    closing_key: str,
    formula: str,
    inputs: dict[str, ObservationInput],
    *,
    as_percentage: bool,
) -> CalculationResultSpec:
    """Compute flow / ((opening + closing) / 2), requiring opening and closing balance sheets."""
    miss = _require_inputs(inputs, (flow_key, opening_key, closing_key), metric_name, formula)
    if miss is not None:
        return miss
    flow = inputs[flow_key]
    opening = inputs[opening_key]
    closing = inputs[closing_key]

    currencies = {i.currency for i in (flow, opening, closing) if i.currency is not None}
    if len(currencies) > 1:
        return _fail(
            metric_name,
            formula,
            CalculationStatus.CURRENCY_MISMATCH,
            f"Incompatible currencies: {sorted(currencies)}",
        )
    ccy = next(iter(currencies), None)

    units = {i.unit for i in (flow, opening, closing)}
    if len(units) > 1:
        return _fail(
            metric_name,
            formula,
            CalculationStatus.INCOMPATIBLE_UNITS,
            f"Incompatible units: {sorted(units)}",
            currency=ccy,
        )

    if (
        opening.period_end is not None
        and closing.period_end is not None
        and opening.period_end >= closing.period_end
    ):
        return _fail(
            metric_name,
            formula,
            CalculationStatus.INCOMPATIBLE_PERIODS,
            "Opening balance period_end must precede closing balance period_end",
            currency=ccy,
        )

    avg_balance = (opening.value + closing.value) / Decimal("2")
    if avg_balance == Decimal("0"):
        return _fail(
            metric_name,
            formula,
            CalculationStatus.ZERO_DENOMINATOR,
            "Average balance denominator is zero",
            currency=ccy,
        )
    if avg_balance < Decimal("0"):
        return _fail(
            metric_name,
            formula,
            CalculationStatus.INVALID_INPUT,
            f"Average balance denominator cannot be negative ({avg_balance})",
            currency=ccy,
        )
    raw = (flow.value / avg_balance) * (Decimal("100") if as_percentage else Decimal("1"))
    return CalculationResultSpec(
        metric_name=metric_name,
        formula=formula,
        formula_version=FORMULA_VERSION,
        status=CalculationStatus.VALID,
        output_value=quantize_decimal(raw),
        output_unit=MetricUnit.PERCENT.value if as_percentage else MetricUnit.RATIO.value,
        currency=ccy,
    )


def calc_free_cash_flow(inputs: dict[str, ObservationInput]) -> CalculationResultSpec:
    """Compute Free Cash Flow = Operating Cash Flow - Capital Expenditure."""
    formula = "Operating Cash Flow - Capital Expenditure"
    miss = _require_inputs(
        inputs, ("operating_cash_flow", "capital_expenditure"), "free_cash_flow", formula
    )
    if miss is not None:
        return miss
    ocf = inputs["operating_cash_flow"]
    capex = inputs["capital_expenditure"]
    err_status, ccy, err_msg = check_same_period_and_currency([ocf, capex])
    if err_status is not None:
        return _fail(
            "free_cash_flow", formula, err_status, err_msg or "Incompatible inputs", currency=ccy
        )

    warnings: list[str] = []
    capex_outflow = capex.value
    if capex_outflow < Decimal("0"):
        capex_outflow = abs(capex_outflow)
        warnings.append(
            "Capital expenditure was negative (outflow-signed); used |Capital Expenditure|"
        )
    out = quantize_decimal(ocf.value - capex_outflow)
    return CalculationResultSpec(
        metric_name="free_cash_flow",
        formula=formula,
        formula_version=FORMULA_VERSION,
        status=CalculationStatus.VALID,
        output_value=out,
        output_unit=ocf.unit,
        currency=ccy,
        warnings=warnings,
    )


def calc_earnings_per_share(inputs: dict[str, ObservationInput]) -> CalculationResultSpec:
    """Compute basic Earnings Per Share = Net Income / Weighted Average Shares Outstanding."""
    formula = "Net Income / Shares Outstanding"
    miss = _require_inputs(
        inputs, ("net_income", "shares_outstanding"), "earnings_per_share", formula
    )
    if miss is not None:
        return miss
    ni = inputs["net_income"]
    shares = inputs["shares_outstanding"]
    if shares.unit != MetricUnit.SHARES.value and shares.unit != MetricUnit.UNITS.value:
        return _fail(
            "earnings_per_share",
            formula,
            CalculationStatus.INCOMPATIBLE_UNITS,
            f"Shares input must have shares/units unit, got {shares.unit}",
            currency=ni.currency,
        )
    if (ni.period_start, ni.period_end) != (shares.period_start, shares.period_end):
        return _fail(
            "earnings_per_share",
            formula,
            CalculationStatus.INCOMPATIBLE_PERIODS,
            "Net Income and Shares Outstanding periods do not match",
            currency=ni.currency,
        )
    if shares.value == Decimal("0"):
        return _fail(
            "earnings_per_share",
            formula,
            CalculationStatus.ZERO_DENOMINATOR,
            "Shares Outstanding is zero",
            currency=ni.currency,
        )
    if shares.value < Decimal("0"):
        return _fail(
            "earnings_per_share",
            formula,
            CalculationStatus.INVALID_INPUT,
            "Shares Outstanding cannot be negative",
            currency=ni.currency,
        )
    return CalculationResultSpec(
        metric_name="earnings_per_share",
        formula=formula,
        formula_version=FORMULA_VERSION,
        status=CalculationStatus.VALID,
        output_value=quantize_decimal(ni.value / shares.value),
        output_unit=MetricUnit.CURRENCY.value,
        currency=ni.currency,
    )


def calc_price_to_earnings(inputs: dict[str, ObservationInput]) -> CalculationResultSpec:
    """Compute Price-to-Earnings Ratio = Market Close Price / Earnings Per Share."""
    formula = "Market Close Price / Earnings Per Share"
    miss = _require_inputs(
        inputs, ("market_price", "earnings_per_share"), "price_to_earnings", formula
    )
    if miss is not None:
        return miss
    price = inputs["market_price"]
    eps = inputs["earnings_per_share"]
    if price.currency != eps.currency:
        return _fail(
            "price_to_earnings",
            formula,
            CalculationStatus.CURRENCY_MISMATCH,
            f"Market price currency ({price.currency}) mismatches EPS currency ({eps.currency})",
        )
    if eps.value == Decimal("0"):
        return _fail(
            "price_to_earnings",
            formula,
            CalculationStatus.ZERO_DENOMINATOR,
            "Earnings Per Share is zero",
            currency=price.currency,
        )
    if eps.value < Decimal("0"):
        return _fail(
            "price_to_earnings",
            formula,
            CalculationStatus.INVALID_INPUT,
            f"Negative EPS ({eps.value}) renders standard P/E ratio invalid/unmeaningful",
            currency=price.currency,
        )
    warnings: list[str] = []
    if (
        price.observation_timestamp is not None
        and eps.period_end is not None
        and price.observation_timestamp.date() < eps.period_end
    ):
        return _fail(
            "price_to_earnings",
            formula,
            CalculationStatus.INCOMPATIBLE_PERIODS,
            "Market price timestamp precedes EPS reporting period_end",
            currency=price.currency,
        )
    return CalculationResultSpec(
        metric_name="price_to_earnings",
        formula=formula,
        formula_version=FORMULA_VERSION,
        status=CalculationStatus.VALID,
        output_value=quantize_decimal(price.value / eps.value),
        output_unit=MetricUnit.RATIO.value,
        currency=price.currency,
        warnings=warnings,
    )
