"""Reusable deterministic financial, market, portfolio, and economic analytics."""

import math
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.core.processing_types import CalculationStatus
from app.processing.calculations.base import (
    CalculationResultSpec,
    ObservationInput,
    quantize_decimal,
)
from app.processing.calculations.calculation_registry import CALCULATION_REGISTRY


def compute_percentage_change(
    current: Decimal,
    previous: Decimal,
) -> Decimal | None:
    """Compute exact percentage change ((current - previous) / abs(previous)) * 100."""
    if previous == Decimal("0"):
        return None
    raw = ((current - previous) / abs(previous)) * Decimal("100")
    return quantize_decimal(raw)


def compute_delta_bps(
    current_pct: Decimal,
    previous_pct: Decimal,
) -> Decimal:
    """Compute margin delta in basis points (1% = 100 bps)."""
    return quantize_decimal((current_pct - previous_pct) * Decimal("100"))


def compute_cash_conversion(
    operating_cash_flow: Decimal,
    net_income: Decimal,
) -> Decimal | None:
    """Compute OCF / Net Income ratio when net income is positive."""
    if net_income <= Decimal("0"):
        return None
    return quantize_decimal(operating_cash_flow / net_income)


def evaluate_phase5_ratio(
    metric_name: str,
    inputs: dict[str, ObservationInput],
) -> CalculationResultSpec:
    """Delegate ratio evaluation to the Phase 5 versioned CALCULATION_REGISTRY."""
    spec = CALCULATION_REGISTRY.get(metric_name)
    if spec is None:
        return CalculationResultSpec(
            metric_name=metric_name,
            formula="unsupported",
            formula_version="2026.12.v1",
            status=CalculationStatus.INVALID_INPUT,
            error_message=f"Unsupported Phase 5 metric {metric_name!r}",
        )
    return spec.evaluator(inputs, "default")


@dataclass(frozen=True, slots=True)
class PricePoint:
    """Normalized chronological market price observation."""

    observation_date: date
    close_price: Decimal
    adjusted_close: Decimal | None = None
    volume: Decimal | None = None
    currency: str = "USD"
    evidence_id: UUID | None = None

    @property
    def effective_close(self) -> Decimal:
        return self.adjusted_close if self.adjusted_close is not None else self.close_price


def compute_market_series_stats(
    points: list[PricePoint],
    *,
    annualization_factor: int = 252,
) -> dict[str, Any]:
    """Compute deterministic total return, MA, annualized volatility, and max drawdown."""
    ordered = sorted(points, key=lambda p: p.observation_date)
    n = len(ordered)
    if n == 0:
        return {
            "observation_count": 0,
            "total_return_pct": None,
            "annualized_volatility_pct": None,
            "max_drawdown_pct": None,
            "moving_average_5": None,
            "moving_average_20": None,
            "corporate_action_adjusted": False,
            "limitations": ["No market price observations supplied."],
        }

    closes = [p.effective_close for p in ordered]
    adjusted_used = any(
        p.adjusted_close is not None and p.adjusted_close != p.close_price for p in ordered
    )
    limitations: list[str] = []

    total_ret: Decimal | None = None
    if n >= 2 and closes[0] > Decimal("0"):
        total_ret = compute_percentage_change(closes[-1], closes[0])
    else:
        limitations.append("At least 2 positive observations required for total return.")

    ma5 = quantize_decimal(sum(closes[-5:], Decimal("0")) / Decimal("5")) if n >= 5 else None
    ma20 = quantize_decimal(sum(closes[-20:], Decimal("0")) / Decimal("20")) if n >= 20 else None

    # Daily log-free simple returns for transparent deterministic math.
    returns: list[float] = []
    for idx in range(1, n):
        prev = closes[idx - 1]
        if prev > Decimal("0"):
            returns.append(float((closes[idx] - prev) / prev))

    ann_vol_pct: Decimal | None = None
    if len(returns) >= 5:
        mean_r = sum(returns) / len(returns)
        var = sum((r - mean_r) ** 2 for r in returns) / (len(returns) - 1)
        std = math.sqrt(max(0.0, var))
        ann_vol_pct = quantize_decimal(Decimal(str(std * math.sqrt(annualization_factor) * 100)))
    else:
        limitations.append(
            "Fewer than 5 return intervals; annualized volatility marked unavailable."
        )

    # Max peak-to-trough drawdown across observed series.
    max_dd_pct: Decimal | None = None
    if n >= 2:
        peak = closes[0]
        worst = Decimal("0")
        for px in closes:
            if px > peak:
                peak = px
            if peak > Decimal("0"):
                dd = (px - peak) / peak
                if dd < worst:
                    worst = dd
        max_dd_pct = quantize_decimal(worst * Decimal("100"))

    return {
        "observation_count": n,
        "start_date": ordered[0].observation_date.isoformat(),
        "end_date": ordered[-1].observation_date.isoformat(),
        "latest_close": str(ordered[-1].close_price),
        "latest_effective_close": str(closes[-1]),
        "total_return_pct": str(total_ret) if total_ret is not None else None,
        "annualized_volatility_pct": str(ann_vol_pct) if ann_vol_pct is not None else None,
        "max_drawdown_pct": str(max_dd_pct) if max_dd_pct is not None else None,
        "moving_average_5": str(ma5) if ma5 is not None else None,
        "moving_average_20": str(ma20) if ma20 is not None else None,
        "corporate_action_adjusted": adjusted_used,
        "currency": ordered[-1].currency,
        "limitations": limitations,
    }


def compute_pearson_correlation(
    series_a: list[float],
    series_b: list[float],
    *,
    min_observations: int = 5,
) -> float | None:
    """Compute sample Pearson correlation if both series satisfy minimum overlap."""
    n = min(len(series_a), len(series_b))
    if n < min_observations:
        return None
    a = series_a[:n]
    b = series_b[:n]
    mean_a = sum(a) / n
    mean_b = sum(b) / n
    num = sum((x - mean_a) * (y - mean_b) for x, y in zip(a, b, strict=True))
    den_a = math.sqrt(sum((x - mean_a) ** 2 for x in a))
    den_b = math.sqrt(sum((y - mean_b) ** 2 for y in b))
    if den_a <= 1e-12 or den_b <= 1e-12:
        return None
    corr = num / (den_a * den_b)
    return round(max(-1.0, min(1.0, corr)), 6)


def compute_portfolio_analytics(
    holdings: list[dict[str, Any]],
    *,
    price_histories: dict[str, list[PricePoint]] | None = None,
    benchmark: dict[str, Any] | None = None,
    portfolio_currency: str = "USD",
    min_correlation_window: int = 5,
) -> dict[str, Any]:
    """Deterministically analyze weights, HHI, correlation, drawdown, and stress scenarios."""
    if not holdings:
        return {
            "total_market_value": None,
            "positions": [],
            "hhi_concentration": None,
            "effective_positions": None,
            "limitations": ["No holdings supplied."],
        }

    price_histories = price_histories or {}
    valued_positions: list[dict[str, Any]] = []
    missing_price_tickers: list[str] = []
    fx_mismatch_tickers: list[str] = []
    total_mv = Decimal("0")

    for h in holdings:
        ticker = str(h.get("ticker") or h.get("symbol") or "UNKNOWN").upper()
        qty = Decimal(str(h.get("quantity", "0")))
        ccy = str(h.get("currency") or portfolio_currency).upper()
        if ccy != portfolio_currency.upper():
            fx_mismatch_tickers.append(ticker)
        unit_price_raw = h.get("current_price") or h.get("market_price")
        if unit_price_raw is None and ticker in price_histories and price_histories[ticker]:
            pts = sorted(price_histories[ticker], key=lambda p: p.observation_date)
            unit_price_raw = pts[-1].effective_close
        if unit_price_raw is None:
            missing_price_tickers.append(ticker)
            unit_price_raw = h.get("average_purchase_price")
        unit_price = Decimal(str(unit_price_raw)) if unit_price_raw is not None else None
        mv = quantize_decimal(qty * unit_price) if unit_price is not None else None
        if mv is not None:
            total_mv += mv

        valued_positions.append(
            {
                "ticker": ticker,
                "security_id": str(h.get("security_id")) if h.get("security_id") else None,
                "asset_class": str(h.get("asset_class") or h.get("security_type") or "equity"),
                "sector": str(h.get("sector") or "UNCLASSIFIED"),
                "country": str(h.get("country") or "UNCLASSIFIED"),
                "currency": ccy,
                "quantity": str(qty),
                "unit_price": str(unit_price) if unit_price is not None else None,
                "market_value": str(mv) if mv is not None else None,
                "price_source": (
                    "missing_market_price_used_cost"
                    if ticker in missing_price_tickers and unit_price is not None
                    else "market_price"
                    if unit_price is not None
                    else "unavailable"
                ),
            }
        )

    asset_exp: dict[str, Decimal] = {}
    sector_exp: dict[str, Decimal] = {}
    geo_exp: dict[str, Decimal] = {}
    ccy_exp: dict[str, Decimal] = {}
    hhi = Decimal("0")

    for pos in valued_positions:
        mv_str = pos["market_value"]
        if mv_str is not None and total_mv > Decimal("0"):
            w = Decimal(mv_str) / total_mv
            pos["weight_pct"] = str(quantize_decimal(w * Decimal("100")))
            hhi += w * w
            asset_exp[pos["asset_class"]] = asset_exp.get(pos["asset_class"], Decimal("0")) + w
            sector_exp[pos["sector"]] = sector_exp.get(pos["sector"], Decimal("0")) + w
            geo_exp[pos["country"]] = geo_exp.get(pos["country"], Decimal("0")) + w
            ccy_exp[pos["currency"]] = ccy_exp.get(pos["currency"], Decimal("0")) + w
        else:
            pos["weight_pct"] = None

    effective_n = quantize_decimal(Decimal("1") / hhi) if hhi > Decimal("0") else None
    sorted_weights = sorted(
        (Decimal(p["weight_pct"]) for p in valued_positions if p["weight_pct"] is not None),
        reverse=True,
    )
    top1_pct = sorted_weights[0] if sorted_weights else None
    top3_pct = quantize_decimal(sum(sorted_weights[:3], Decimal("0"))) if sorted_weights else None

    # Return streams aligned by date for weighted portfolio performance and pairwise correlation.
    date_returns_by_ticker: dict[str, dict[date, float]] = {}
    per_ticker_stats: dict[str, dict[str, Any]] = {}
    for ticker, pts in price_histories.items():
        ordered = sorted(pts, key=lambda p: p.observation_date)
        per_ticker_stats[ticker] = compute_market_series_stats(ordered)
        r_map: dict[date, float] = {}
        for idx in range(1, len(ordered)):
            prev = ordered[idx - 1].effective_close
            if prev > Decimal("0"):
                r_map[ordered[idx].observation_date] = float(
                    (ordered[idx].effective_close - prev) / prev
                )
        date_returns_by_ticker[ticker] = r_map

    # Pairwise correlations on common overlapping return dates.
    tickers_with_series = sorted(date_returns_by_ticker.keys())
    correlation_matrix: dict[str, dict[str, float | None]] = {}
    for t1 in tickers_with_series:
        correlation_matrix[t1] = {}
        for t2 in tickers_with_series:
            if t1 == t2:
                correlation_matrix[t1][t2] = 1.0
                continue
            common_dates = sorted(
                set(date_returns_by_ticker[t1].keys()) & set(date_returns_by_ticker[t2].keys())
            )
            sa = [date_returns_by_ticker[t1][d] for d in common_dates]
            sb = [date_returns_by_ticker[t2][d] for d in common_dates]
            correlation_matrix[t1][t2] = compute_pearson_correlation(
                sa, sb, min_observations=min_correlation_window
            )

    # Realized weighted portfolio series across common dates where all weighted holdings have data.
    weighted_tickers = [
        p["ticker"]
        for p in valued_positions
        if p["weight_pct"] is not None and p["ticker"] in date_returns_by_ticker
    ]
    realized_return_pct: Decimal | None = None
    portfolio_vol_pct: Decimal | None = None
    portfolio_max_dd_pct: Decimal | None = None
    if (
        len(weighted_tickers) == len([p for p in valued_positions if p["weight_pct"] is not None])
        and weighted_tickers
    ):
        common = set.intersection(
            *(set(date_returns_by_ticker[t].keys()) for t in weighted_tickers)
        )
        ordered_dates = sorted(common)
        if len(ordered_dates) >= 2:
            weight_map = {
                p["ticker"]: float(Decimal(p["weight_pct"]) / Decimal("100"))
                for p in valued_positions
                if p["weight_pct"] is not None
            }
            port_rets = [
                sum(weight_map[t] * date_returns_by_ticker[t][d] for t in weighted_tickers)
                for d in ordered_dates
            ]
            cum = 1.0
            peak = 1.0
            worst_dd = 0.0
            for r in port_rets:
                cum *= 1.0 + r
                peak = max(peak, cum)
                if peak > 0:
                    worst_dd = min(worst_dd, (cum - peak) / peak)
            realized_return_pct = quantize_decimal(Decimal(str((cum - 1.0) * 100.0)))
            portfolio_max_dd_pct = quantize_decimal(Decimal(str(worst_dd * 100.0)))
            if len(port_rets) >= 5:
                mean_p = sum(port_rets) / len(port_rets)
                var_p = sum((r - mean_p) ** 2 for r in port_rets) / (len(port_rets) - 1)
                portfolio_vol_pct = quantize_decimal(
                    Decimal(str(math.sqrt(max(0.0, var_p)) * math.sqrt(252) * 100.0))
                )

    benchmark_comparison: dict[str, Any] = {"status": "unavailable"}
    if benchmark:
        bm_currency = str(benchmark.get("currency") or portfolio_currency).upper()
        bm_ret_raw = benchmark.get("total_return_pct")
        if bm_currency != portfolio_currency.upper():
            benchmark_comparison = {
                "status": "currency_mismatch",
                "benchmark_name": benchmark.get("name", "Supplied Benchmark"),
                "benchmark_currency": bm_currency,
                "portfolio_currency": portfolio_currency.upper(),
                "warning": (
                    "Benchmark currency differs from portfolio base currency; "
                    "excess return omitted."
                ),
            }
        elif realized_return_pct is not None and bm_ret_raw is not None:
            bm_ret = Decimal(str(bm_ret_raw))
            benchmark_comparison = {
                "status": "compared",
                "benchmark_name": benchmark.get("name", "Supplied Benchmark"),
                "benchmark_return_pct": str(quantize_decimal(bm_ret)),
                "portfolio_return_pct": str(realized_return_pct),
                "excess_return_pct": str(quantize_decimal(realized_return_pct - bm_ret)),
            }

    # Explicit hypothetical scenario shocks (never presented as realized historical performance).
    scenarios: list[dict[str, Any]] = []
    if total_mv > Decimal("0"):
        scenarios = [
            {
                "scenario_name": "Equity market drawdown -15%",
                "is_hypothetical": True,
                "shock_assumption": "Uniform -15% shock on equity weight share.",
                "estimated_portfolio_impact_pct": str(
                    quantize_decimal(asset_exp.get("equity", Decimal("0")) * Decimal("-15"))
                ),
            },
            {
                "scenario_name": "Interest rate +150 bps shock",
                "is_hypothetical": True,
                "shock_assumption": (
                    "Assumed -6% duration impact on fixed-income weight and -4% "
                    "discount-rate shock on equity weight."
                ),
                "estimated_portfolio_impact_pct": str(
                    quantize_decimal(
                        asset_exp.get("bond", Decimal("0")) * Decimal("-6")
                        + asset_exp.get("equity", Decimal("0")) * Decimal("-4")
                    )
                ),
            },
            {
                "scenario_name": "Inflation surprise +200 bps",
                "is_hypothetical": True,
                "shock_assumption": (
                    "Assumed -5% real valuation pressure across equities and bonds."
                ),
                "estimated_portfolio_impact_pct": "-5.000000",
            },
            {
                "scenario_name": "Foreign currency -10% depreciation vs base currency",
                "is_hypothetical": True,
                "shock_assumption": (
                    "Applies -10% FX translation shock to non-base-currency holdings."
                ),
                "estimated_portfolio_impact_pct": str(
                    quantize_decimal(
                        sum(
                            (w for c, w in ccy_exp.items() if c != portfolio_currency.upper()),
                            Decimal("0"),
                        )
                        * Decimal("-10")
                    )
                ),
            },
        ]

    limitations: list[str] = []
    if missing_price_tickers:
        limitations.append(
            f"Missing current market prices for {', '.join(missing_price_tickers)}; "
            "fell back to average cost where supplied."
        )
    if fx_mismatch_tickers:
        limitations.append(
            f"Multi-currency holdings detected ({', '.join(fx_mismatch_tickers)}); "
            "FX normalization should be reviewed."
        )
    if not weighted_tickers or realized_return_pct is None:
        limitations.append(
            "Incomplete overlapping security price histories prevented full multi-asset "
            "realized return calculation."
        )

    return {
        "total_market_value": str(quantize_decimal(total_mv)) if total_mv > Decimal("0") else None,
        "base_currency": portfolio_currency.upper(),
        "positions": valued_positions,
        "asset_allocation": {
            k: str(quantize_decimal(v * Decimal("100"))) for k, v in sorted(asset_exp.items())
        },
        "sector_exposure": {
            k: str(quantize_decimal(v * Decimal("100"))) for k, v in sorted(sector_exp.items())
        },
        "geographic_exposure": {
            k: str(quantize_decimal(v * Decimal("100"))) for k, v in sorted(geo_exp.items())
        },
        "currency_exposure": {
            k: str(quantize_decimal(v * Decimal("100"))) for k, v in sorted(ccy_exp.items())
        },
        "hhi_concentration": str(quantize_decimal(hhi)) if hhi > Decimal("0") else None,
        "effective_positions": str(effective_n) if effective_n is not None else None,
        "top_1_weight_pct": str(top1_pct) if top1_pct is not None else None,
        "top_3_weight_pct": str(top3_pct) if top3_pct is not None else None,
        "realized_return_pct": str(realized_return_pct)
        if realized_return_pct is not None
        else None,
        "annualized_volatility_pct": (
            str(portfolio_vol_pct) if portfolio_vol_pct is not None else None
        ),
        "max_drawdown_pct": (
            str(portfolio_max_dd_pct) if portfolio_max_dd_pct is not None else None
        ),
        "per_security_stats": per_ticker_stats,
        "correlation_matrix": correlation_matrix,
        "correlation_min_observations": min_correlation_window,
        "benchmark_comparison": benchmark_comparison,
        "scenario_analysis": scenarios,
        "limitations": limitations,
    }
