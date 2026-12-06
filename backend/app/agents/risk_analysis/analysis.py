"""Versioned deterministic rule-based risk evaluation and weight-sensitivity analyzer."""

from decimal import Decimal
from typing import Any

from app.agents.risk_analysis.prompts import RISK_SCORING_RULE_VERSION
from app.agents.risk_analysis.schemas import (
    RiskAnalysisReport,
    RiskRegisterEntry,
    RiskSeverity,
)

DEFAULT_PILLAR_WEIGHTS: dict[str, Decimal] = {
    "financial": Decimal("0.30"),
    "business": Decimal("0.20"),
    "market": Decimal("0.25"),
    "regulatory": Decimal("0.10"),
    "macroeconomic": Decimal("0.15"),
}

_SEVERITY_SCORE: dict[RiskSeverity, Decimal] = {
    RiskSeverity.LOW: Decimal("1.0"),
    RiskSeverity.MODERATE: Decimal("2.0"),
    RiskSeverity.HIGH: Decimal("3.0"),
    RiskSeverity.CRITICAL: Decimal("4.0"),
}


def _score_to_severity(score: Decimal | None) -> RiskSeverity:
    if score is None:
        return RiskSeverity.INSUFFICIENT_INFORMATION
    if score >= Decimal("3.35"):
        return RiskSeverity.CRITICAL
    if score >= Decimal("2.45"):
        return RiskSeverity.HIGH
    if score >= Decimal("1.55"):
        return RiskSeverity.MODERATE
    return RiskSeverity.LOW


def _weighted_score(
    pillar_levels: dict[str, RiskSeverity],
    weights: dict[str, Decimal],
) -> tuple[Decimal | None, Decimal]:
    """Compute weighted deterministic rule score across pillars with valid data."""
    avail_weight = Decimal("0")
    weighted_sum = Decimal("0")
    for pillar, sev in pillar_levels.items():
        if sev in _SEVERITY_SCORE:
            w = weights.get(pillar, Decimal("0"))
            avail_weight += w
            weighted_sum += w * _SEVERITY_SCORE[sev]
    if avail_weight < Decimal("0.30"):
        return None, avail_weight
    return (weighted_sum / avail_weight).quantize(Decimal("0.01")), avail_weight


def analyze_risks(
    *,
    financial_domain: dict[str, Any] | None,
    market_domain: dict[str, Any] | None,
    economic_domain: dict[str, Any] | None,
    portfolio_domain: dict[str, Any] | None,
    risk_disclosures: list[dict[str, Any]],
    evidence_ids: list[str],
    calculation_ids: list[str],
) -> tuple[RiskAnalysisReport, list[str]]:
    """Evaluate multi-pillar risks deterministically with documented weights and sensitivity."""
    assumptions: list[str] = [
        f"Risk classification follows deterministic rule version {RISK_SCORING_RULE_VERSION}; "
        "ordinal severity levels (1..4 scale) are heuristics, not default probabilities.",
        "Weights across observed pillars re-normalize only if observed pillar weight >= 0.30; "
        "below 0.30, overall risk defaults to INSUFFICIENT_INFORMATION.",
    ]
    limitations: list[str] = []
    unresolved_questions: list[str] = []
    warnings: list[str] = []

    fin_risks: list[RiskRegisterEntry] = []
    biz_risks: list[RiskRegisterEntry] = []
    mkt_risks: list[RiskRegisterEntry] = []
    reg_risks: list[RiskRegisterEntry] = []
    mac_risks: list[RiskRegisterEntry] = []
    critical_concerns: list[str] = []
    mitigations: list[str] = []
    trends: list[str] = []

    # 1. Financial risks from Financial Statement Analysis ratios & cash conversion.
    fin_ratios = {
        str(r["metric_name"]): r
        for r in ((financial_domain or {}).get("financial_ratios") or [])
        if isinstance(r, dict)
    }
    if fin_ratios:
        cr = fin_ratios.get("current_ratio", {})
        dte = fin_ratios.get("debt_to_equity", {})
        fcf = fin_ratios.get("free_cash_flow", {})
        om = fin_ratios.get("operating_margin", {})

        if cr.get("status") == "valid" and cr.get("value") is not None:
            cr_val = Decimal(str(cr["value"]))
            if cr_val < Decimal("1.0"):
                sev = RiskSeverity.HIGH if cr_val < Decimal("0.75") else RiskSeverity.MODERATE
                fin_risks.append(
                    RiskRegisterEntry(
                        risk_id="fin-liquidity-01",
                        risk_category="financial",
                        description=(
                            f"Tight near-term liquidity with current_ratio={cr_val}x (< 1.0x)."
                        ),
                        evidence_ids=evidence_ids,
                        calculation_ids=(
                            [cr["calculation_id"]] if cr.get("calculation_id") else calculation_ids
                        ),
                        likelihood=sev,
                        potential_impact=RiskSeverity.HIGH,
                        severity=sev,
                        time_horizon="short_term",
                        supporting_metrics={"current_ratio": str(cr_val)},
                        residual_uncertainty=(
                            "Debt maturity schedule and revolving credit lines not modeled."
                        ),
                    )
                )

        if dte.get("status") == "valid" and dte.get("value") is not None:
            dte_val = Decimal(str(dte["value"]))
            if dte_val >= Decimal("2.5"):
                sev = RiskSeverity.CRITICAL if dte_val >= Decimal("4.0") else RiskSeverity.HIGH
                fin_risks.append(
                    RiskRegisterEntry(
                        risk_id="fin-leverage-01",
                        risk_category="financial",
                        description=f"Elevated financial leverage with debt_to_equity={dte_val}x.",
                        evidence_ids=evidence_ids,
                        calculation_ids=(
                            [dte["calculation_id"]]
                            if dte.get("calculation_id")
                            else calculation_ids
                        ),
                        likelihood=RiskSeverity.HIGH,
                        potential_impact=sev,
                        severity=sev,
                        time_horizon="medium_term",
                        supporting_metrics={"debt_to_equity": str(dte_val)},
                        residual_uncertainty=(
                            "Fixed vs floating debt mix requires footnote disclosure review."
                        ),
                    )
                )
            elif dte_val < Decimal("1.0"):
                mitigations.append(f"Moderate balance-sheet leverage (debt_to_equity={dte_val}x).")

        if fcf.get("status") == "valid" and fcf.get("value") is not None:
            fcf_val = Decimal(str(fcf["value"]))
            if fcf_val < Decimal("0"):
                fin_risks.append(
                    RiskRegisterEntry(
                        risk_id="fin-fcf-01",
                        risk_category="financial",
                        description=(
                            f"Negative free cash flow ({fcf_val}) increases financing reliance."
                        ),
                        evidence_ids=evidence_ids,
                        calculation_ids=(
                            [fcf["calculation_id"]]
                            if fcf.get("calculation_id")
                            else calculation_ids
                        ),
                        likelihood=RiskSeverity.HIGH,
                        potential_impact=RiskSeverity.HIGH,
                        severity=RiskSeverity.HIGH,
                        time_horizon="medium_term",
                        supporting_metrics={"free_cash_flow": str(fcf_val)},
                        residual_uncertainty=(
                            "Growth vs maintenance CapEx split not separately disclosed."
                        ),
                    )
                )
            else:
                mitigations.append(f"Positive free cash flow buffer ({fcf_val}).")

        if (
            om.get("status") == "valid"
            and om.get("value") is not None
            and Decimal(str(om["value"])) < Decimal("0")
        ):
            fin_risks.append(
                RiskRegisterEntry(
                    risk_id="fin-margin-01",
                    risk_category="financial",
                    description=(
                        f"Negative operating margin ({om['value']}%) signals core operating losses."
                    ),
                    evidence_ids=evidence_ids,
                    calculation_ids=calculation_ids,
                    likelihood=RiskSeverity.HIGH,
                    potential_impact=RiskSeverity.HIGH,
                    severity=RiskSeverity.HIGH,
                    time_horizon="short_term",
                    supporting_metrics={"operating_margin": str(om["value"])},
                    residual_uncertainty=(
                        "Cyclical vs structural cost drivers require segment review."
                    ),
                )
            )
    else:
        unresolved_questions.append(
            "Financial statement ratios unavailable for quantitative leverage/liquidity checks."
        )

    # 2. Market risks from Market Research series & Portfolio concentration.
    mkt_stats = (market_domain or {}).get("market_positioning", {}).get("price_analytics") or {}
    if mkt_stats.get("annualized_volatility_pct") or mkt_stats.get("max_drawdown_pct"):
        vol_str = mkt_stats.get("annualized_volatility_pct")
        dd_str = mkt_stats.get("max_drawdown_pct")
        if vol_str is not None and Decimal(str(vol_str)) >= Decimal("35"):
            mkt_risks.append(
                RiskRegisterEntry(
                    risk_id="mkt-vol-01",
                    risk_category="market",
                    description=f"Elevated realized equity volatility ({vol_str}% annualized).",
                    evidence_ids=evidence_ids,
                    likelihood=RiskSeverity.HIGH,
                    potential_impact=RiskSeverity.MODERATE,
                    severity=RiskSeverity.HIGH,
                    time_horizon="short_term",
                    supporting_metrics={"annualized_volatility_pct": vol_str},
                    residual_uncertainty=(
                        "Realized historical volatility may diverge from forward implied "
                        "volatility."
                    ),
                )
            )
        if dd_str is not None and Decimal(str(dd_str)) <= Decimal("-25"):
            mkt_risks.append(
                RiskRegisterEntry(
                    risk_id="mkt-dd-01",
                    risk_category="market",
                    description=f"Material peak-to-trough drawdown observed ({dd_str}%).",
                    evidence_ids=evidence_ids,
                    likelihood=RiskSeverity.MODERATE,
                    potential_impact=RiskSeverity.HIGH,
                    severity=RiskSeverity.HIGH,
                    time_horizon="medium_term",
                    supporting_metrics={"max_drawdown_pct": dd_str},
                    residual_uncertainty="Drawdown depth depends on sampled lookback window.",
                )
            )

    if portfolio_domain and portfolio_domain.get("top_1_weight_pct") is not None:
        top1 = Decimal(str(portfolio_domain["top_1_weight_pct"]))
        if top1 >= Decimal("25"):
            mkt_risks.append(
                RiskRegisterEntry(
                    risk_id="port-conc-01",
                    risk_category="market",
                    description=(
                        f"Portfolio single-position concentration {top1}% exceeds 25% threshold."
                    ),
                    evidence_ids=evidence_ids,
                    likelihood=RiskSeverity.HIGH,
                    potential_impact=RiskSeverity.HIGH,
                    severity=RiskSeverity.HIGH,
                    time_horizon="multi_horizon",
                    supporting_metrics={"top_1_weight_pct": str(top1)},
                    residual_uncertainty=(
                        "Correlation spikes under stress could amplify concentration loss."
                    ),
                )
            )

    # 3. Qualitative & regulatory / business risk disclosures.
    for idx, disc in enumerate(risk_disclosures):
        cat = str(disc.get("category") or "business").lower()
        sev_raw = str(disc.get("severity") or "MODERATE").upper()
        sev = (
            RiskSeverity(sev_raw) if sev_raw in RiskSeverity.__members__ else RiskSeverity.MODERATE
        )
        entry = RiskRegisterEntry(
            risk_id=f"disc-{cat}-{idx + 1}",
            risk_category=cat,
            description=str(disc.get("description") or disc.get("summary") or "Disclosed risk"),
            evidence_ids=[str(disc["evidence_id"])] if disc.get("evidence_id") else evidence_ids,
            likelihood=sev,
            potential_impact=sev,
            severity=sev,
            time_horizon=str(disc.get("time_horizon") or "medium_term"),
            supporting_metrics=dict(disc.get("metrics") or {}),
            mitigation_factors=list(disc.get("mitigations") or []),
            residual_uncertainty=str(
                disc.get("uncertainty") or "Relies on disclosure completeness."
            ),
        )
        if cat == "regulatory":
            reg_risks.append(entry)
        elif cat == "financial":
            fin_risks.append(entry)
        elif cat == "market":
            mkt_risks.append(entry)
        elif cat == "macroeconomic":
            mac_risks.append(entry)
        else:
            biz_risks.append(entry)

    # Check conflicting evidence: bullish market signals vs high financial risk.
    if (market_domain or {}).get("bullish_factors") and any(
        r.severity in (RiskSeverity.HIGH, RiskSeverity.CRITICAL) for r in fin_risks
    ):
        trends.append(
            "Conflicting signals preserved: positive market momentum coexists with "
            "elevated balance-sheet/cash-flow risks."
        )

    # 4. Macroeconomic risk signals.
    econ_ov = (economic_domain or {}).get("economic_overview") or {}
    if (economic_domain or {}).get("macroeconomic_risks"):
        for idx, msg in enumerate(economic_domain["macroeconomic_risks"][:3]):
            mac_risks.append(
                RiskRegisterEntry(
                    risk_id=f"macro-{idx + 1}",
                    risk_category="macroeconomic",
                    description=str(msg),
                    evidence_ids=evidence_ids,
                    likelihood=RiskSeverity.MODERATE,
                    potential_impact=RiskSeverity.MODERATE,
                    severity=RiskSeverity.MODERATE,
                    time_horizon="medium_term",
                    residual_uncertainty=(
                        "Company pass-through sensitivity varies by hedging and contracts."
                    ),
                )
            )

    def _pillar_severity(items: list[RiskRegisterEntry], *, data_present: bool) -> RiskSeverity:
        if items:
            rank = {
                RiskSeverity.LOW: 1,
                RiskSeverity.MODERATE: 2,
                RiskSeverity.HIGH: 3,
                RiskSeverity.CRITICAL: 4,
            }
            return max(items, key=lambda i: rank.get(i.severity, 0)).severity
        return RiskSeverity.LOW if data_present else RiskSeverity.INSUFFICIENT_INFORMATION

    pillar_levels: dict[str, RiskSeverity] = {
        "financial": _pillar_severity(fin_risks, data_present=bool(fin_ratios)),
        "business": _pillar_severity(
            biz_risks,
            data_present=any(d.get("category") in (None, "business") for d in risk_disclosures),
        ),
        "market": _pillar_severity(
            mkt_risks,
            data_present=bool(
                mkt_stats.get("observation_count") or (portfolio_domain or {}).get("positions")
            ),
        ),
        "regulatory": _pillar_severity(
            reg_risks, data_present=any(d.get("category") == "regulatory" for d in risk_disclosures)
        ),
        "macroeconomic": _pillar_severity(
            mac_risks, data_present=bool(econ_ov.get("series_count"))
        ),
    }

    base_score, avail_w = _weighted_score(pillar_levels, DEFAULT_PILLAR_WEIGHTS)
    fin_heavy_score, _ = _weighted_score(
        pillar_levels,
        {
            "financial": Decimal("0.50"),
            "business": Decimal("0.15"),
            "market": Decimal("0.15"),
            "regulatory": Decimal("0.10"),
            "macroeconomic": Decimal("0.10"),
        },
    )
    mkt_heavy_score, _ = _weighted_score(
        pillar_levels,
        {
            "financial": Decimal("0.20"),
            "business": Decimal("0.15"),
            "market": Decimal("0.40"),
            "regulatory": Decimal("0.10"),
            "macroeconomic": Decimal("0.15"),
        },
    )
    overall_sev = _score_to_severity(base_score)

    all_entries = fin_risks + biz_risks + mkt_risks + reg_risks + mac_risks
    for entry in all_entries:
        if entry.severity in (RiskSeverity.HIGH, RiskSeverity.CRITICAL):
            critical_concerns.append(f"[{entry.risk_category.upper()}] {entry.description}")

    if overall_sev == RiskSeverity.INSUFFICIENT_INFORMATION:
        limitations.append(
            f"Observed pillar weight coverage ({avail_w:.2f}) is below minimum 0.30 "
            "threshold; overall risk marked INSUFFICIENT_INFORMATION."
        )
        unresolved_questions.append(
            "Additional validated financial, market, or regulatory disclosures required "
            "before scoring overall risk."
        )

    missing_pillars = [
        k for k, v in pillar_levels.items() if v == RiskSeverity.INSUFFICIENT_INFORMATION
    ]
    if missing_pillars:
        limitations.append(
            "Missing quantitative/disclosure inputs for risk pillar(s): "
            f"{', '.join(missing_pillars)}."
        )

    report = RiskAnalysisReport(
        overall_risk_assessment={
            "classification": str(overall_sev),
            "rule_version": RISK_SCORING_RULE_VERSION,
            "formula": "sum(weight_i * ordinal_severity_i) / sum(available_weights)",
            "rule_score_1_to_4": str(base_score) if base_score is not None else None,
            "available_weight_coverage": str(avail_w),
            "weights_used": {k: str(v) for k, v in DEFAULT_PILLAR_WEIGHTS.items()},
            "weight_sensitivity": {
                "financial_heavy_score": str(fin_heavy_score) if fin_heavy_score else None,
                "financial_heavy_classification": str(_score_to_severity(fin_heavy_score)),
                "market_heavy_score": str(mkt_heavy_score) if mkt_heavy_score else None,
                "market_heavy_classification": str(_score_to_severity(mkt_heavy_score)),
            },
            "calibration_note": (
                "Deterministic ordinal rule score (not a statistical probability of loss)."
            ),
        },
        financial_risks=fin_risks,
        business_risks=biz_risks,
        market_risks=mkt_risks,
        regulatory_risks=reg_risks,
        macroeconomic_risks=mac_risks,
        risk_register=all_entries,
        risk_severity={k: str(v) for k, v in pillar_levels.items()},
        risk_mitigations=mitigations,
        risk_trends=trends,
        critical_concerns=critical_concerns,
        assumptions=assumptions,
        limitations=limitations,
        unresolved_questions=unresolved_questions,
    )
    return report, warnings
