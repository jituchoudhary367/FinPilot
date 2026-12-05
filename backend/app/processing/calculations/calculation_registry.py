"""Versioned deterministic calculation registry."""

from collections.abc import Callable
from dataclasses import dataclass

from app.processing.calculations.base import CalculationResultSpec, ObservationInput
from app.processing.calculations.financial_ratios import (
    FORMULA_VERSION,
    calc_average_balance_metric,
    calc_earnings_per_share,
    calc_free_cash_flow,
    calc_percentage_ratio,
    calc_price_to_earnings,
    calc_quick_ratio,
    calc_simple_ratio,
)


@dataclass(frozen=True)
class CalculationSpec:
    """Declarative specification and evaluator for a supported deterministic financial metric."""

    metric_name: str
    formula: str
    formula_version: str
    evaluator: Callable[[dict[str, ObservationInput], str], CalculationResultSpec]


CALCULATION_REGISTRY: dict[str, CalculationSpec] = {
    "gross_profit_margin": CalculationSpec(
        metric_name="gross_profit_margin",
        formula="Gross Profit / Revenue * 100",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_percentage_ratio(
            "gross_profit_margin",
            "gross_profit",
            "revenue",
            "Gross Profit / Revenue * 100",
            inputs,
        ),
    ),
    "operating_margin": CalculationSpec(
        metric_name="operating_margin",
        formula="Operating Income / Revenue * 100",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_percentage_ratio(
            "operating_margin",
            "operating_income",
            "revenue",
            "Operating Income / Revenue * 100",
            inputs,
        ),
    ),
    "net_profit_margin": CalculationSpec(
        metric_name="net_profit_margin",
        formula="Net Income / Revenue * 100",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_percentage_ratio(
            "net_profit_margin",
            "net_income",
            "revenue",
            "Net Income / Revenue * 100",
            inputs,
        ),
    ),
    "return_on_assets": CalculationSpec(
        metric_name="return_on_assets",
        formula="Net Income / Average Total Assets * 100",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_average_balance_metric(
            "return_on_assets",
            "net_income",
            "total_assets_opening",
            "total_assets_closing",
            "Net Income / Average Total Assets * 100",
            inputs,
            as_percentage=True,
        ),
    ),
    "return_on_equity": CalculationSpec(
        metric_name="return_on_equity",
        formula="Net Income / Average Shareholders' Equity * 100",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_average_balance_metric(
            "return_on_equity",
            "net_income",
            "shareholders_equity_opening",
            "shareholders_equity_closing",
            "Net Income / Average Shareholders' Equity * 100",
            inputs,
            as_percentage=True,
        ),
    ),
    "current_ratio": CalculationSpec(
        metric_name="current_ratio",
        formula="Current Assets / Current Liabilities",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_simple_ratio(
            "current_ratio",
            "current_assets",
            "current_liabilities",
            "Current Assets / Current Liabilities",
            inputs,
        ),
    ),
    "quick_ratio": CalculationSpec(
        metric_name="quick_ratio",
        formula="(Current Assets - Inventory - Prepaid Expenses) / Current Liabilities",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, variant: calc_quick_ratio(inputs, variant=variant),
    ),
    "debt_to_equity": CalculationSpec(
        metric_name="debt_to_equity",
        formula="Total Debt / Shareholders' Equity",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_simple_ratio(
            "debt_to_equity",
            "total_debt",
            "shareholders_equity",
            "Total Debt / Shareholders' Equity",
            inputs,
            allow_negative_denominator=False,
        ),
    ),
    "debt_to_assets": CalculationSpec(
        metric_name="debt_to_assets",
        formula="Total Debt / Total Assets",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_simple_ratio(
            "debt_to_assets",
            "total_debt",
            "total_assets",
            "Total Debt / Total Assets",
            inputs,
        ),
    ),
    "asset_turnover": CalculationSpec(
        metric_name="asset_turnover",
        formula="Revenue / Average Total Assets",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_average_balance_metric(
            "asset_turnover",
            "revenue",
            "total_assets_opening",
            "total_assets_closing",
            "Revenue / Average Total Assets",
            inputs,
            as_percentage=False,
        ),
    ),
    "free_cash_flow": CalculationSpec(
        metric_name="free_cash_flow",
        formula="Operating Cash Flow - Capital Expenditure",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_free_cash_flow(inputs),
    ),
    "earnings_per_share": CalculationSpec(
        metric_name="earnings_per_share",
        formula="Net Income / Shares Outstanding",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_earnings_per_share(inputs),
    ),
    "price_to_earnings": CalculationSpec(
        metric_name="price_to_earnings",
        formula="Market Close Price / Earnings Per Share",
        formula_version=FORMULA_VERSION,
        evaluator=lambda inputs, _v: calc_price_to_earnings(inputs),
    ),
}
