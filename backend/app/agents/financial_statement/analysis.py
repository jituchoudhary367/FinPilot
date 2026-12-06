"""Deterministic financial statement, ratio, trend, and earnings quality analyzer."""

from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.agents.financial_statement.schemas import FinancialStatementReport, RatioAssessmentItem
from app.agents.shared.analytics import (
    compute_cash_conversion,
    compute_delta_bps,
    compute_percentage_change,
    evaluate_phase5_ratio,
)
from app.core.processing_types import CalculationStatus
from app.processing.calculations.base import ObservationInput

_TARGET_RATIOS: tuple[str, ...] = (
    "gross_profit_margin",
    "operating_margin",
    "net_profit_margin",
    "return_on_assets",
    "return_on_equity",
    "current_ratio",
    "quick_ratio",
    "debt_to_equity",
    "debt_to_assets",
    "asset_turnover",
    "free_cash_flow",
)

_METRIC_TO_INPUT_ROLE: dict[str, str] = {
    "REVENUE": "revenue",
    "GROSS_PROFIT": "gross_profit",
    "OPERATING_INCOME": "operating_income",
    "NET_INCOME": "net_income",
    "TOTAL_ASSETS": "total_assets",
    "CURRENT_ASSETS": "current_assets",
    "CURRENT_LIABILITIES": "current_liabilities",
    "TOTAL_LIABILITIES": "total_liabilities",
    "TOTAL_DEBT": "total_debt",
    "SHAREHOLDERS_EQUITY": "shareholders_equity",
    "INVENTORY": "inventory",
    "PREPAID_EXPENSES": "prepaid_expenses",
    "OPERATING_CASH_FLOW": "operating_cash_flow",
    "CAPITAL_EXPENDITURE": "capital_expenditure",
}


def _to_obs_input(item: dict[str, Any], index: int, role: str) -> ObservationInput:
    p_start = item.get("period_start")
    p_end = item.get("period_end")
    if isinstance(p_start, str):
        p_start = date.fromisoformat(p_start)
    if isinstance(p_end, str):
        p_end = date.fromisoformat(p_end)
    obs_id = item.get("id")
    return ObservationInput(
        observation_id=UUID(str(obs_id)) if obs_id else UUID(int=index + 1),
        role=role,
        metric_code=str(item["metric_code"]).upper(),
        value=Decimal(str(item["value"])),
        unit=str(item.get("unit") or "currency"),
        currency=str(item["currency"]) if item.get("currency") else None,
        reporting_period_type=str(item.get("reporting_period_type") or "annual"),
        period_start=p_start,
        period_end=p_end,
    )


def _ratio_interpretation(metric_name: str, val_str: str | None, status: str) -> str:
    if val_str is None or status != "valid":
        return f"Unavailable ({status}); not interpolated or fabricated."
    val = Decimal(val_str)
    if metric_name == "current_ratio":
        if val < Decimal("1.0"):
            return (
                f"Current ratio {val}x is below 1.0x, indicating tight near-term liquidity "
                "coverage."
            )
        if val >= Decimal("1.5"):
            return f"Current ratio {val}x reflects comfortable short-term asset coverage."
        return f"Current ratio {val}x indicates balanced near-term liquidity."
    if metric_name == "debt_to_equity":
        if val > Decimal("2.0"):
            return f"Debt-to-equity of {val}x reflects elevated financial leverage."
        return f"Debt-to-equity of {val}x indicates moderate balance-sheet leverage."
    if metric_name == "operating_margin":
        if val < Decimal("0"):
            return f"Operating margin {val}% shows core operating losses."
        if val >= Decimal("20"):
            return f"Operating margin {val}% demonstrates strong operating profitability."
        return f"Operating margin {val}% shows positive core profitability."
    return f"Deterministic {metric_name.replace('_', ' ')} computed as {val}."


def analyze_financial_statements(
    *,
    company_name: str | None,
    statements: list[dict[str, Any]],
    metrics: list[dict[str, Any]],
    persisted_calculations: list[dict[str, Any]],
    reconciliations: list[dict[str, Any]],
) -> tuple[FinancialStatementReport, list[str]]:
    """Run deterministic statement, Phase 5 ratio, trend, and earnings-quality checks."""
    assumptions: list[str] = [
        "Financial ratios rely strictly on Phase 5 persisted calculations or period-matched "
        "Decimal inputs."
    ]
    limitations: list[str] = []
    unresolved_questions: list[str] = []
    warnings: list[str] = []

    if not metrics and not persisted_calculations and not statements:
        unresolved_questions.append(
            "No validated financial statements, metrics, or calculation records exist for this "
            "target."
        )
        limitations.append(
            "Financial statement analysis cannot be completed without verified inputs."
        )
        empty_report = FinancialStatementReport(
            financial_overview={"company_name": company_name, "status": "unavailable"},
            profitability_assessment=(
                "INSUFFICIENT_INFORMATION: Verified income metrics unavailable."
            ),
            liquidity_assessment=(
                "INSUFFICIENT_INFORMATION: Verified balance-sheet liquidity metrics unavailable."
            ),
            leverage_assessment=(
                "INSUFFICIENT_INFORMATION: Verified total debt and equity unavailable."
            ),
            cash_flow_assessment=(
                "INSUFFICIENT_INFORMATION: Verified cash flow metrics unavailable."
            ),
            assumptions=assumptions,
            limitations=limitations,
            unresolved_questions=unresolved_questions,
        )
        return empty_report, warnings

    # Separate metrics strictly by reporting_period_type so annual and quarterly are never mixed.
    by_period_type: dict[str, dict[date, dict[str, dict[str, Any]]]] = {}
    period_types_seen: set[str] = set()
    for m in metrics:
        ptype = str(m.get("reporting_period_type") or "annual")
        period_types_seen.add(ptype)
        p_end_raw = m.get("period_end")
        p_end = date.fromisoformat(p_end_raw) if isinstance(p_end_raw, str) else p_end_raw
        code = str(m["metric_code"]).upper()
        by_period_type.setdefault(ptype, {}).setdefault(p_end, {})[code] = m

    if len(period_types_seen) > 1:
        limitations.append(
            f"Multiple reporting period types present ({', '.join(sorted(period_types_seen))}); "
            "each trend comparison is restricted strictly within matching period types."
        )

    # Prefer annual series when present; otherwise pick the most populated reporting_period_type.
    primary_ptype = (
        "annual"
        if "annual" in by_period_type
        else max(by_period_type.keys(), key=lambda k: len(by_period_type[k]))
        if by_period_type
        else "annual"
    )
    primary_periods = by_period_type.get(primary_ptype, {})
    sorted_dates = sorted(primary_periods.keys())
    latest_date = sorted_dates[-1] if sorted_dates else None
    prev_date = sorted_dates[-2] if len(sorted_dates) >= 2 else None
    latest_map = primary_periods.get(latest_date, {}) if latest_date else {}
    prev_map = primary_periods.get(prev_date, {}) if prev_date else {}

    def _metric_val(source: dict[str, dict[str, Any]], code: str) -> Decimal | None:
        item = source.get(code)
        return Decimal(str(item["value"])) if item and item.get("value") is not None else None

    # Build period-aligned ObservationInputs for latest period & two-period average metrics.
    latest_obs_inputs: dict[str, ObservationInput] = {}
    for idx, (code, item) in enumerate(latest_map.items()):
        role = _METRIC_TO_INPUT_ROLE.get(code)
        if role:
            latest_obs_inputs[role] = _to_obs_input(item, idx, role)

    if prev_map and latest_map:
        if "TOTAL_ASSETS" in prev_map and "TOTAL_ASSETS" in latest_map:
            latest_obs_inputs["total_assets_opening"] = _to_obs_input(
                prev_map["TOTAL_ASSETS"], 500, "total_assets_opening"
            )
            latest_obs_inputs["total_assets_closing"] = _to_obs_input(
                latest_map["TOTAL_ASSETS"], 501, "total_assets_closing"
            )
        if "SHAREHOLDERS_EQUITY" in prev_map and "SHAREHOLDERS_EQUITY" in latest_map:
            latest_obs_inputs["shareholders_equity_opening"] = _to_obs_input(
                prev_map["SHAREHOLDERS_EQUITY"], 502, "shareholders_equity_opening"
            )
            latest_obs_inputs["shareholders_equity_closing"] = _to_obs_input(
                latest_map["SHAREHOLDERS_EQUITY"], 503, "shareholders_equity_closing"
            )

    # Index persisted Phase 5 calculations by metric_name.
    persisted_by_name: dict[str, dict[str, Any]] = {}
    for calc in persisted_calculations:
        mname = str(calc.get("metric_name", "")).lower()
        if mname and mname not in persisted_by_name:
            persisted_by_name[mname] = calc

    ratios: list[RatioAssessmentItem] = []
    calc_payloads: list[dict[str, Any]] = []
    ratio_lookup: dict[str, RatioAssessmentItem] = {}

    for rname in _TARGET_RATIOS:
        if rname in persisted_by_name:
            rec = persisted_by_name[rname]
            val_str = str(rec["output_value"]) if rec.get("output_value") is not None else None
            st = str(rec.get("status", "valid"))
            item = RatioAssessmentItem(
                metric_name=rname,
                value=val_str,
                unit=rec.get("output_unit"),
                currency=rec.get("currency"),
                status=st,
                source_kind="phase5_persisted",
                formula=str(rec.get("formula", "")),
                formula_version=str(rec.get("formula_version", "")),
                calculation_id=str(rec["id"]) if rec.get("id") else None,
                interpretation=_ratio_interpretation(rname, val_str, st),
            )
            calc_payloads.append(
                {
                    "calculation_id": item.calculation_id,
                    "metric_name": rname,
                    "value": val_str,
                    "unit": item.unit,
                    "status": st,
                    "source_kind": "phase5_persisted",
                    "formula_version": item.formula_version,
                }
            )
        else:
            spec_res = evaluate_phase5_ratio(rname, latest_obs_inputs)
            val_str = str(spec_res.output_value) if spec_res.output_value is not None else None
            st = str(spec_res.status)
            item = RatioAssessmentItem(
                metric_name=rname,
                value=val_str,
                unit=spec_res.output_unit,
                currency=spec_res.currency,
                status=st,
                source_kind=(
                    "phase5_runtime_calculated"
                    if spec_res.status == CalculationStatus.VALID
                    else "unavailable"
                ),
                formula=spec_res.formula,
                formula_version=spec_res.formula_version,
                calculation_id=None,
                interpretation=_ratio_interpretation(rname, val_str, st),
            )
            if spec_res.status != CalculationStatus.VALID:
                limitations.append(
                    f"Ratio '{rname}' unavailable ({spec_res.status}): "
                    f"{spec_res.error_message or 'missing inputs'}."
                )
        ratios.append(item)
        ratio_lookup[rname] = item

    # Explicit total debt vs total liabilities check.
    has_total_liabilities = "TOTAL_LIABILITIES" in latest_map
    has_total_debt = "TOTAL_DEBT" in latest_map
    if has_total_liabilities and not has_total_debt:
        limitations.append(
            "TOTAL_LIABILITIES is present while explicit TOTAL_DEBT is unavailable; "
            "total liabilities was NOT substituted into leverage ratios."
        )
        unresolved_questions.append(
            "Explicit short-term + long-term financial debt breakdown needed to compute leverage "
            "ratios."
        )

    # Trend analysis strictly within matching reporting_period_type (`primary_ptype`).
    trends: dict[str, Any] = {
        "reporting_period_type": primary_ptype,
        "periods_covered": [d.isoformat() for d in sorted_dates],
    }
    rev_latest = _metric_val(latest_map, "REVENUE")
    rev_prev = _metric_val(prev_map, "REVENUE")
    ni_latest = _metric_val(latest_map, "NET_INCOME")
    ni_prev = _metric_val(prev_map, "NET_INCOME")
    if rev_latest is not None and rev_prev is not None:
        rev_growth = compute_percentage_change(rev_latest, rev_prev)
        trends["revenue_growth_pct"] = str(rev_growth) if rev_growth is not None else None
    if ni_latest is not None and ni_prev is not None:
        ni_growth = compute_percentage_change(ni_latest, ni_prev)
        trends["net_income_growth_pct"] = str(ni_growth) if ni_growth is not None else None

    # Operating margin delta across consecutive same-type periods.
    if prev_map and latest_map:
        prev_obs = {
            _METRIC_TO_INPUT_ROLE[c]: _to_obs_input(item, idx + 200, _METRIC_TO_INPUT_ROLE[c])
            for idx, (c, item) in enumerate(prev_map.items())
            if c in _METRIC_TO_INPUT_ROLE
        }
        prev_om = evaluate_phase5_ratio("operating_margin", prev_obs)
        cur_om = ratio_lookup.get("operating_margin")
        if (
            prev_om.status == CalculationStatus.VALID
            and prev_om.output_value is not None
            and cur_om is not None
            and cur_om.value is not None
        ):
            trends["operating_margin_delta_bps"] = str(
                compute_delta_bps(Decimal(cur_om.value), prev_om.output_value)
            )

    # Cash conversion & earnings quality checks (non-accusatory, objective observations).
    ocf_latest = _metric_val(latest_map, "OPERATING_CASH_FLOW")
    cash_conv = (
        compute_cash_conversion(ocf_latest, ni_latest)
        if ocf_latest is not None and ni_latest is not None
        else None
    )
    eq_observations: list[str] = []
    if cash_conv is not None:
        if cash_conv < Decimal("0.8"):
            eq_observations.append(
                f"Operating cash flow covers {cash_conv}x of net income (below 0.8x), "
                "warranting closer review of working capital accruals without implying impropriety."
            )
        else:
            eq_observations.append(
                f"Operating cash flow covers {cash_conv}x of net income, supporting cash "
                "conversion quality."
            )
    elif ocf_latest is None:
        unresolved_questions.append(
            "Operating cash flow metric is missing; earnings-to-cash conversion cannot be "
            "quantified."
        )

    restatements = [
        r
        for r in reconciliations
        if r.get("conflict_status") in ("restated", "unresolved_conflict")
    ]
    for r in restatements:
        status_label = str(r.get("conflict_status"))
        eq_observations.append(
            f"Reconciliation notice ({status_label}) on metric {r.get('metric_code')} "
            f"for {r.get('period_key')}: {r.get('rationale')}"
        )
        if status_label == "unresolved_conflict":
            warnings.append(
                f"Conflicting observations remain unresolved for {r.get('metric_code')} "
                f"({r.get('period_key')})."
            )

    strengths: list[str] = []
    weaknesses: list[str] = []
    om_val = ratio_lookup.get("operating_margin")
    if om_val and om_val.value is not None:
        if Decimal(om_val.value) >= Decimal("15"):
            strengths.append(f"Healthy operating margin of {om_val.value}%.")
        elif Decimal(om_val.value) < Decimal("5"):
            weaknesses.append(f"Thin or negative operating margin ({om_val.value}%).")

    cr_val = ratio_lookup.get("current_ratio")
    if cr_val and cr_val.value is not None:
        if Decimal(cr_val.value) >= Decimal("1.5"):
            strengths.append(f"Solid short-term liquidity (current ratio {cr_val.value}x).")
        elif Decimal(cr_val.value) < Decimal("1.0"):
            weaknesses.append(f"Current ratio below 1.0x ({cr_val.value}x).")

    dte_val = ratio_lookup.get("debt_to_equity")
    if dte_val and dte_val.value is not None and Decimal(dte_val.value) > Decimal("2.0"):
        weaknesses.append(f"Elevated debt-to-equity ratio ({dte_val.value}x).")

    fcf_val = ratio_lookup.get("free_cash_flow")
    if fcf_val and fcf_val.value is not None:
        if Decimal(fcf_val.value) > Decimal("0"):
            strengths.append(
                f"Positive free cash flow ({fcf_val.value} {fcf_val.currency or ''}).".strip()
            )
        else:
            weaknesses.append(
                f"Negative free cash flow ({fcf_val.value} {fcf_val.currency or ''}).".strip()
            )

    prof_assess = (
        f"Operating margin={om_val.value}%, net margin={ratio_lookup['net_profit_margin'].value}%"
        if om_val
        and om_val.value is not None
        and ratio_lookup["net_profit_margin"].value is not None
        else "Profitability ratios partially unavailable due to missing statement inputs."
    )
    liq_assess = (
        f"Current ratio={cr_val.value}x, "
        f"quick ratio={ratio_lookup['quick_ratio'].value or 'unavailable'}"
        if cr_val and cr_val.value is not None
        else "Liquidity assessment incomplete: current assets or current liabilities unavailable."
    )
    lev_assess = (
        f"Debt-to-equity={dte_val.value}x, "
        f"debt-to-assets={ratio_lookup['debt_to_assets'].value or 'unavailable'}x"
        if dte_val and dte_val.value is not None
        else "Leverage assessment unavailable without verified TOTAL_DEBT and SHAREHOLDERS_EQUITY."
    )
    cf_assess = (
        f"Free cash flow={fcf_val.value if fcf_val and fcf_val.value else 'unavailable'}, "
        f"OCF/Net Income={cash_conv if cash_conv is not None else 'unavailable'}"
    )

    report = FinancialStatementReport(
        financial_overview={
            "company_name": company_name,
            "primary_period_type": primary_ptype,
            "latest_period_end": latest_date.isoformat() if latest_date else None,
            "statement_count": len(statements),
            "metric_count": len(metrics),
            "persisted_calculation_count": len(persisted_calculations),
        },
        income_statement_analysis={
            "revenue": str(rev_latest) if rev_latest is not None else None,
            "gross_profit": str(_metric_val(latest_map, "GROSS_PROFIT"))
            if "GROSS_PROFIT" in latest_map
            else None,
            "operating_income": str(_metric_val(latest_map, "OPERATING_INCOME"))
            if "OPERATING_INCOME" in latest_map
            else None,
            "net_income": str(ni_latest) if ni_latest is not None else None,
        },
        balance_sheet_analysis={
            "total_assets": str(_metric_val(latest_map, "TOTAL_ASSETS"))
            if "TOTAL_ASSETS" in latest_map
            else None,
            "current_assets": str(_metric_val(latest_map, "CURRENT_ASSETS"))
            if "CURRENT_ASSETS" in latest_map
            else None,
            "current_liabilities": str(_metric_val(latest_map, "CURRENT_LIABILITIES"))
            if "CURRENT_LIABILITIES" in latest_map
            else None,
            "total_debt": str(_metric_val(latest_map, "TOTAL_DEBT"))
            if "TOTAL_DEBT" in latest_map
            else None,
            "total_liabilities": str(_metric_val(latest_map, "TOTAL_LIABILITIES"))
            if "TOTAL_LIABILITIES" in latest_map
            else None,
            "shareholders_equity": str(_metric_val(latest_map, "SHAREHOLDERS_EQUITY"))
            if "SHAREHOLDERS_EQUITY" in latest_map
            else None,
        },
        cash_flow_analysis={
            "operating_cash_flow": str(ocf_latest) if ocf_latest is not None else None,
            "capital_expenditure": str(_metric_val(latest_map, "CAPITAL_EXPENDITURE"))
            if "CAPITAL_EXPENDITURE" in latest_map
            else None,
            "cash_conversion_ratio": str(cash_conv) if cash_conv is not None else None,
        },
        financial_ratios=ratios,
        historical_trends=trends,
        profitability_assessment=prof_assess,
        liquidity_assessment=liq_assess,
        leverage_assessment=lev_assess,
        cash_flow_assessment=cf_assess,
        earnings_quality_observations=eq_observations,
        financial_strengths=strengths,
        financial_weaknesses=weaknesses,
        assumptions=assumptions,
        limitations=limitations,
        unresolved_questions=unresolved_questions,
    )
    return report, warnings
