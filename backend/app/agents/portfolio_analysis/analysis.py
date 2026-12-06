"""Quantitative Portfolio Analysis builder wrapping deterministic analytics."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.agents.portfolio_analysis.schemas import PortfolioAnalysisReport
from app.agents.shared.analytics import PricePoint, compute_portfolio_analytics


def _to_date(val: Any) -> date:
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if isinstance(val, datetime):
        return val.date()
    return date.fromisoformat(str(val)[:10])


def analyze_portfolio(
    *,
    portfolio_name: str | None,
    base_currency: str,
    holdings: list[dict[str, Any]],
    raw_price_histories: dict[str, list[dict[str, Any]]],
    benchmark: dict[str, Any] | None,
) -> tuple[PortfolioAnalysisReport, list[str]]:
    """Evaluate portfolio weights, HHI, correlation, drawdown, benchmark, and scenarios."""
    assumptions: list[str] = [
        "Realized portfolio returns require overlapping dated return intervals across all "
        "weighted holdings; hypothetical shocks are strictly labeled non-realized.",
        "Correlation coefficients require at least 5 overlapping return observations and do "
        "not imply causation.",
    ]
    limitations: list[str] = []
    unresolved_questions: list[str] = []
    warnings: list[str] = []

    if not holdings:
        unresolved_questions.append(
            "No authorized portfolio holdings supplied; portfolio analysis unavailable without "
            "fabrication."
        )
        limitations.append("Portfolio holdings data is missing.")
        return (
            PortfolioAnalysisReport(
                portfolio_overview={"portfolio_name": portfolio_name, "status": "unavailable"},
                diversification_assessment="INSUFFICIENT_INFORMATION: No holdings supplied.",
                assumptions=assumptions,
                limitations=limitations,
                unresolved_questions=unresolved_questions,
            ),
            warnings,
        )

    parsed_histories: dict[str, list[PricePoint]] = {}
    for ticker, bars in raw_price_histories.items():
        pts: list[PricePoint] = []
        for b in bars:
            pts.append(
                PricePoint(
                    observation_date=_to_date(b.get("observation_timestamp") or b.get("date")),
                    close_price=Decimal(str(b["close_price"])),
                    adjusted_close=(
                        Decimal(str(b["adjusted_close"]))
                        if b.get("adjusted_close") is not None
                        else None
                    ),
                    currency=str(b.get("currency") or base_currency),
                    evidence_id=UUID(str(b["evidence_id"])) if b.get("evidence_id") else None,
                )
            )
        parsed_histories[ticker.upper()] = pts

    metrics = compute_portfolio_analytics(
        holdings,
        price_histories=parsed_histories,
        benchmark=benchmark,
        portfolio_currency=base_currency,
    )
    limitations.extend(metrics.get("limitations") or [])
    if metrics.get("benchmark_comparison", {}).get("status") == "currency_mismatch":
        warnings.append(metrics["benchmark_comparison"]["warning"])

    portfolio_risks: list[str] = []
    top1 = metrics.get("top_1_weight_pct")
    eff_n = metrics.get("effective_positions")
    hhi = metrics.get("hhi_concentration")
    if top1 is not None and Decimal(top1) >= Decimal("35"):
        portfolio_risks.append(
            f"High single-security concentration: top position represents {top1}%."
        )

    sector_exp = metrics.get("sector_exposure") or {}
    for sec, wt in sector_exp.items():
        if Decimal(wt) >= Decimal("50"):
            portfolio_risks.append(f"High sector concentration in {sec} ({wt}%).")

    if eff_n is not None and Decimal(eff_n) < Decimal("2.5") and len(holdings) >= 4:
        div_assess = (
            f"Low effective diversification (effective_positions={eff_n}, HHI={hhi}) despite "
            f"{len(holdings)} holdings due to concentrated weight distribution."
        )
    elif eff_n is not None and Decimal(eff_n) >= Decimal("4.0"):
        div_assess = (
            f"Balanced weight dispersion (effective_positions={eff_n}, HHI={hhi}); "
            "correlation and tail-regime sensitivity still limit full diversification."
        )
    else:
        div_assess = (
            "Moderate concentration profile "
            f"(effective_positions={eff_n or 'unavailable'}, HHI={hhi or 'unavailable'})."
        )

    report = PortfolioAnalysisReport(
        portfolio_overview={
            "portfolio_name": portfolio_name or "Workspace Portfolio",
            "base_currency": base_currency.upper(),
            "holding_count": len(holdings),
            "total_market_value": metrics.get("total_market_value"),
        },
        holdings_analysis=metrics.get("positions") or [],
        asset_allocation=metrics.get("asset_allocation") or {},
        sector_exposure=sector_exp,
        geographic_exposure=metrics.get("geographic_exposure") or {},
        currency_exposure=metrics.get("currency_exposure") or {},
        concentration_analysis={
            "hhi_concentration": hhi,
            "effective_positions": eff_n,
            "top_1_weight_pct": top1,
            "top_3_weight_pct": metrics.get("top_3_weight_pct"),
        },
        historical_performance={
            "realized_return_pct": metrics.get("realized_return_pct"),
            "per_security_stats": metrics.get("per_security_stats") or {},
        },
        benchmark_comparison=metrics.get("benchmark_comparison") or {},
        volatility_analysis={
            "portfolio_annualized_volatility_pct": metrics.get("annualized_volatility_pct"),
        },
        drawdown_analysis={
            "portfolio_max_drawdown_pct": metrics.get("max_drawdown_pct"),
        },
        correlation_analysis={
            "matrix": metrics.get("correlation_matrix") or {},
            "min_observations_required": metrics.get("correlation_min_observations", 5),
            "causation_disclaimer": (
                "Correlation measures co-movement over sampled dates, not causation."
            ),
        },
        scenario_analysis=metrics.get("scenario_analysis") or [],
        portfolio_risks=portfolio_risks,
        diversification_assessment=div_assess,
        assumptions=assumptions,
        limitations=limitations,
        unresolved_questions=unresolved_questions,
    )
    return report, warnings
