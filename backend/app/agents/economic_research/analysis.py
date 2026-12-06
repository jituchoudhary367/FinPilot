"""Deterministic macroeconomic indicator trend, revision, real-vs-nominal, and scenario analyzer."""

from decimal import Decimal
from typing import Any

from app.agents.economic_research.schemas import EconomicResearchReport
from app.processing.calculations.base import quantize_decimal


def analyze_economic_environment(
    *,
    indicators: list[dict[str, Any]],
    target_geography: str | None,
    target_sector: str | None,
    policy_notes: list[dict[str, Any]],
    forecasts: list[dict[str, Any]],
) -> tuple[EconomicResearchReport, list[str]]:
    """Analyze verified macroeconomic series preserving revisions, scopes, and hypotheticals."""
    assumptions: list[str] = [
        "Macroeconomic indicator comparisons are separated strictly by geographic_scope, "
        "country_code, unit, and nominal/real classification."
    ]
    limitations: list[str] = []
    unresolved_questions: list[str] = []
    warnings: list[str] = []

    if not indicators and not policy_notes:
        unresolved_questions.append(
            "No macroeconomic indicator observations or policy records were supplied for analysis."
        )
        limitations.append("Macroeconomic backdrop cannot be verified without indicator records.")
        return (
            EconomicResearchReport(
                economic_overview={"status": "unavailable", "target_geography": target_geography},
                assumptions=assumptions,
                limitations=limitations,
                unresolved_questions=unresolved_questions,
            ),
            warnings,
        )

    # Group revisions per `(indicator_code, geographic_scope, country_code, unit)`.
    by_series: dict[tuple[str, str, str | None, str], list[dict[str, Any]]] = {}
    geo_scopes_seen: set[str] = set()
    revisions_detected: list[str] = []
    preliminary_items: list[str] = []

    for row in indicators:
        code = str(row["indicator_code"]).upper()
        scope = str(row.get("geographic_scope") or "country")
        country = row.get("country_code")
        unit = str(row.get("unit") or "percent")
        geo_label = country or scope
        geo_scopes_seen.add(geo_label)
        s_key = (code, scope, country, unit)
        by_series.setdefault(s_key, []).append(row)
        if row.get("is_preliminary"):
            preliminary_items.append(f"{code} ({row.get('observation_period')})")

    if (
        target_geography
        and geo_scopes_seen
        and target_geography.upper() not in {g.upper() for g in geo_scopes_seen if g}
    ):
        msg = (
            f"Geographic scope mismatch: target={target_geography.upper()} "
            f"vs observed={sorted(geo_scopes_seen)}; avoiding cross-region extrapolation."
        )
        limitations.append(msg)
        warnings.append(msg)

    normalized_summary_rows: list[dict[str, Any]] = []
    latest_by_category: dict[str, dict[str, Any]] = {}

    for (code, scope, country, unit), rows in sorted(by_series.items()):
        # Preserve revision ordering within each observation_period cleanly.
        by_period: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            by_period.setdefault(str(r["observation_period"]), []).append(r)

        latest_per_period: list[dict[str, Any]] = []
        for period_key in sorted(by_period.keys()):
            revs = sorted(by_period[period_key], key=lambda x: int(x.get("revision_number", 1)))
            if len(revs) > 1:
                revisions_detected.append(
                    f"{code} {period_key}: revised from {revs[0]['value']} "
                    f"(rev {revs[0].get('revision_number', 1)}) "
                    f"to {revs[-1]['value']} (rev {revs[-1].get('revision_number', 1)})"
                )
            chosen = revs[-1]
            latest_per_period.append(chosen)

        latest = latest_per_period[-1]
        prev = latest_per_period[-2] if len(latest_per_period) >= 2 else None
        change: Decimal | None = None
        if prev is not None and latest.get("unit") == prev.get("unit"):
            change = quantize_decimal(Decimal(str(latest["value"])) - Decimal(str(prev["value"])))

        measure_basis = (
            "real"
            if ("REAL" in code or bool(latest.get("is_real")))
            else "nominal"
            if ("NOMINAL" in code or latest.get("is_real") is False)
            else "unspecified"
        )
        entry = {
            "indicator_code": code,
            "indicator_name": latest.get("indicator_name") or code,
            "geographic_scope": scope,
            "country_code": country,
            "observation_period": latest.get("observation_period"),
            "publication_date": latest.get("publication_date"),
            "revision_number": int(latest.get("revision_number", 1)),
            "is_preliminary": bool(latest.get("is_preliminary", False)),
            "measure_basis": measure_basis,
            "value": str(latest["value"]),
            "unit": unit,
            "period_change": str(change) if change is not None else None,
            "evidence_id": str(latest["evidence_id"]) if latest.get("evidence_id") else None,
        }
        normalized_summary_rows.append(entry)

        if "GDP" in code:
            latest_by_category["gdp"] = entry
        elif any(k in code for k in ("CPI", "PCE", "INFLATION")):
            latest_by_category["inflation"] = entry
        elif any(k in code for k in ("RATE", "FED_FUNDS", "REPO", "YIELD", "TREASURY")):
            latest_by_category["interest_rate"] = entry
        elif any(k in code for k in ("UNEMP", "PAYROLL", "LABOR", "EMP")):
            latest_by_category["employment"] = entry
        elif any(k in code for k in ("DEFICIT", "FISCAL", "DEBT")):
            latest_by_category["fiscal"] = entry

    if revisions_detected:
        limitations.append(
            f"Data revisions observed and preserved: {'; '.join(revisions_detected[:5])}."
        )
    if preliminary_items:
        limitations.append(
            "Preliminary releases detected (subject to revision): "
            f"{', '.join(preliminary_items[:5])}."
        )

    # Real policy spread when nominal policy rate and inflation share geography and percent unit.
    rate_entry = latest_by_category.get("interest_rate")
    infl_entry = latest_by_category.get("inflation")
    real_rate_spread: str | None = None
    if (
        rate_entry
        and infl_entry
        and rate_entry.get("unit") == "percent"
        and infl_entry.get("unit") == "percent"
        and rate_entry.get("country_code") == infl_entry.get("country_code")
    ):
        real_rate_spread = str(
            quantize_decimal(Decimal(rate_entry["value"]) - Decimal(infl_entry["value"]))
        )

    monetary_notes = [
        p for p in policy_notes if str(p.get("policy_type", "")).lower() == "monetary"
    ]
    fiscal_notes = [p for p in policy_notes if str(p.get("policy_type", "")).lower() == "fiscal"]

    industry_implications: list[str] = []
    company_implications: list[str] = []
    macro_risks: list[str] = []
    if (
        infl_entry
        and infl_entry.get("unit") == "percent"
        and Decimal(infl_entry["value"]) >= Decimal("3.5")
    ):
        macro_risks.append(
            f"Elevated inflation ({infl_entry['value']}% in "
            f"{infl_entry['observation_period']}) risks prolonged restrictive monetary policy."
        )
        industry_implications.append(
            "Inferred impact: margin pressure for input-intensive industries lacking pricing power."
        )
    if (
        rate_entry
        and rate_entry.get("unit") == "percent"
        and Decimal(rate_entry["value"]) >= Decimal("4.5")
    ):
        macro_risks.append(
            f"Restrictive interest rate backdrop ({rate_entry['value']}% in "
            f"{rate_entry['observation_period']}) raises refinancing costs."
        )
        company_implications.append(
            f"Inferred impact for {target_sector or 'leveraged companies'}: "
            "higher floating-rate and refinancing sensitivity."
        )

    scenarios = [
        {
            "scenario_name": "Higher inflation & +100 bps policy rate path",
            "is_hypothetical": True,
            "implication": (
                "Increases discount rates and debt-service burden; "
                "favors net-cash and pricing-power businesses."
            ),
        },
        {
            "scenario_name": "Lower GDP growth / economic slowdown",
            "is_hypothetical": True,
            "implication": (
                "Pressures cyclical revenue demand while potentially prompting policy easing."
            ),
        },
        {
            "scenario_name": "Currency depreciation / FX volatility",
            "is_hypothetical": True,
            "implication": (
                "Raises imported input costs while benefiting unhedged foreign-revenue exporters."
            ),
        },
    ]

    report = EconomicResearchReport(
        economic_overview={
            "series_count": len(by_series),
            "observation_count": len(indicators),
            "geographies_observed": sorted(geo_scopes_seen),
            "revisions_detected_count": len(revisions_detected),
            "implied_real_policy_spread_pct": real_rate_spread,
        },
        gdp_analysis=latest_by_category.get("gdp", {"status": "unavailable"}),
        inflation_analysis=latest_by_category.get("inflation", {"status": "unavailable"}),
        interest_rate_analysis=rate_entry or {"status": "unavailable"},
        employment_analysis=latest_by_category.get("employment", {"status": "unavailable"}),
        monetary_policy={
            "notes": monetary_notes or ["No monetary policy communications supplied."],
            "implied_real_rate_spread_pct": real_rate_spread,
        },
        fiscal_policy={
            "fiscal_indicator": latest_by_category.get("fiscal", {"status": "unavailable"}),
            "notes": fiscal_notes or ["No fiscal policy records supplied."],
        },
        economic_indicators=normalized_summary_rows,
        economic_outlook={
            "forecasts_supplied": [{**f, "is_forecast_not_fact": True} for f in forecasts],
            "note": "Forecasts are strictly labeled non-observed projections.",
        },
        scenario_analysis=scenarios,
        industry_implications=industry_implications,
        company_implications=company_implications,
        macroeconomic_risks=macro_risks,
        assumptions=assumptions,
        limitations=limitations,
        unresolved_questions=unresolved_questions,
    )
    return report, warnings
