"""Deterministic Market Research domain analyzer combining disclosures, quotes, & series."""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.agents.market_research.schemas import MarketResearchReport
from app.agents.shared.analytics import PricePoint, compute_market_series_stats


def _parse_date(value: Any) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    return date.fromisoformat(str(value)[:10])


def analyze_market_research(
    *,
    company_info: dict[str, Any] | None,
    securities: list[dict[str, Any]],
    price_bars: list[dict[str, Any]],
    disclosures: list[dict[str, Any]],
    competitors: list[dict[str, Any]],
    mcp_tool_payloads: list[dict[str, Any]],
    stale_threshold_days: int = 180,
) -> tuple[MarketResearchReport, list[str]]:
    """Build an evidence-backed MarketResearchReport flagging missing/stale/conflicting facts."""
    assumptions: list[str] = [
        "Competitor comparisons and industry growth claims are restricted strictly to "
        "supplied disclosures and verified market records."
    ]
    limitations: list[str] = []
    unresolved_questions: list[str] = []
    warnings: list[str] = []

    price_points: list[PricePoint] = []
    for bar in price_bars:
        price_points.append(
            PricePoint(
                observation_date=_parse_date(bar.get("observation_timestamp") or bar.get("date")),
                close_price=Decimal(str(bar["close_price"])),
                adjusted_close=(
                    Decimal(str(bar["adjusted_close"]))
                    if bar.get("adjusted_close") is not None
                    else None
                ),
                volume=Decimal(str(bar["volume"])) if bar.get("volume") is not None else None,
                currency=str(bar.get("currency") or "USD"),
                evidence_id=UUID(str(bar["evidence_id"])) if bar.get("evidence_id") else None,
            )
        )
    series_stats = compute_market_series_stats(price_points)
    limitations.extend(series_stats.get("limitations") or [])

    # Extract quote values from MCP tool responses and detect cross-source discrepancies.
    mcp_quotes: list[dict[str, Any]] = []
    for item in mcp_tool_payloads:
        res = item.get("result")
        if isinstance(res, dict) and ("price" in res or "ticker" in res):
            mcp_quotes.append(
                {
                    "provider_code": item.get("provider_code"),
                    "trust_tier": item.get("trust_tier"),
                    "execution_id": str(item.get("execution_id")),
                    "ticker": res.get("ticker"),
                    "price": res.get("price"),
                    "currency": res.get("currency"),
                    "retrieved_at": item.get("retrieved_at"),
                }
            )

    # Check for conflicting disclosure signals or stale announcements.
    bullish_factors: list[str] = []
    bearish_factors: list[str] = []
    neutral_factors: list[str] = []
    market_developments: list[dict[str, Any]] = []
    growth_drivers: list[str] = []
    market_risks: list[str] = []

    today = datetime.now(tz=UTC).date()
    stale_count = 0
    positive_claims = 0
    negative_claims = 0
    for disc in disclosures:
        pub_raw = disc.get("publication_date")
        is_stale = False
        if pub_raw:
            pub_d = _parse_date(pub_raw)
            if (today - pub_d).days > stale_threshold_days:
                is_stale = True
                stale_count += 1
        sentiment = str(disc.get("sentiment") or "neutral").lower()
        summary_txt = str(disc.get("summary") or disc.get("title") or "").strip()
        if not summary_txt:
            continue
        dev_entry = {
            "title": disc.get("title") or "Disclosure",
            "summary": summary_txt,
            "publication_date": str(pub_raw) if pub_raw else None,
            "source_provider": disc.get("provider_code"),
            "trust_tier": disc.get("trust_tier"),
            "is_stale": is_stale,
            "sentiment": sentiment,
            "evidence_id": str(disc["evidence_id"]) if disc.get("evidence_id") else None,
        }
        market_developments.append(dev_entry)
        label = f"{summary_txt} [source={disc.get('provider_code') or 'workspace'}" + (
            ", stale]" if is_stale else "]"
        )
        if sentiment in ("bullish", "positive"):
            positive_claims += 1
            bullish_factors.append(label)
            if disc.get("is_growth_driver"):
                growth_drivers.append(summary_txt)
        elif sentiment in ("bearish", "negative"):
            negative_claims += 1
            bearish_factors.append(label)
            if disc.get("is_risk"):
                market_risks.append(summary_txt)
        else:
            neutral_factors.append(label)

    if stale_count > 0:
        limitations.append(
            f"{stale_count} disclosure(s) exceed the {stale_threshold_days}-day freshness "
            "threshold and are flagged stale."
        )
    if positive_claims > 0 and negative_claims > 0:
        neutral_factors.append(
            f"Conflicting market disclosures observed ({positive_claims} positive vs "
            f"{negative_claims} negative); both sides preserved."
        )

    # Quantitative series signals.
    tot_ret_str = series_stats.get("total_return_pct")
    if tot_ret_str is not None:
        tot_ret = Decimal(tot_ret_str)
        if tot_ret > Decimal("10"):
            bullish_factors.append(
                f"Observed positive market price return of {tot_ret}% over sampled horizon."
            )
        elif tot_ret < Decimal("-10"):
            bearish_factors.append(
                f"Observed market drawdown/decline of {tot_ret}% over sampled horizon."
            )
        else:
            neutral_factors.append(
                f"Range-bound observed market return of {tot_ret}% over sampled horizon."
            )

    ann_vol_str = series_stats.get("annualized_volatility_pct")
    if ann_vol_str is not None and Decimal(ann_vol_str) >= Decimal("35"):
        market_risks.append(f"Elevated annualized price volatility of {ann_vol_str}%.")

    # Check quote cross-source discrepancy if multiple quotes exist for the same ticker.
    if len(mcp_quotes) >= 2:
        prices = [Decimal(str(q["price"])) for q in mcp_quotes if q.get("price") is not None]
        if prices and max(prices) > Decimal("0"):
            spread_pct = ((max(prices) - min(prices)) / max(prices)) * Decimal("100")
            if spread_pct > Decimal("5"):
                msg = (
                    f"Conflicting MCP quote prices detected (spread={spread_pct:.2f}%); "
                    "preserved all sources."
                )
                warnings.append(msg)
                limitations.append(msg)

    if not disclosures and not price_points and not mcp_quotes and company_info is None:
        unresolved_questions.append(
            "No company profile, market price bars, disclosures, or MCP quotes were available."
        )
    if not competitors:
        unresolved_questions.append(
            "No competitor dataset supplied; relative market share is marked unavailable "
            "rather than estimated."
        )
    if not price_points and not mcp_quotes:
        unresolved_questions.append(
            "No verified security price bars or live MCP quotes supplied for market "
            "trend evaluation."
        )

    company_overview = dict(company_info or {})
    if securities:
        company_overview["securities"] = securities
    if not company_overview:
        company_overview = {"status": "unavailable"}

    business_model = {
        "sector": company_overview.get("sector"),
        "industry": company_overview.get("industry"),
        "country": company_overview.get("country"),
        "description": company_overview.get("description") or "No business description recorded.",
        "revenue_segments": company_overview.get("revenue_segments") or "unavailable",
    }
    industry_analysis = {
        "sector": company_overview.get("sector"),
        "industry": company_overview.get("industry"),
        "growth_trends": (
            growth_drivers if growth_drivers else "Verified industry growth rate unavailable."
        ),
        "demand_and_supply_notes": (
            [d["summary"] for d in market_developments[:3]]
            if market_developments
            else ["No verified industry supply/demand disclosures supplied."]
        ),
    }
    competitive_landscape = {
        "competitors": competitors,
        "market_share_status": (
            "supplied" if any("market_share_pct" in c for c in competitors) else "unavailable"
        ),
        "concentration_notes": (
            "Evaluated strictly from supplied competitor records."
            if competitors
            else "Peer competitor metrics unavailable."
        ),
    }
    market_positioning = {
        "price_analytics": series_stats,
        "mcp_quotes": mcp_quotes,
    }
    market_outlook = {
        "uncertainties": unresolved_questions,
        "catalysts": growth_drivers,
        "stance_note": (
            "Balanced summary preserving positive, negative, and neutral market evidence."
        ),
    }

    report = MarketResearchReport(
        company_overview=company_overview,
        business_model=business_model,
        industry_analysis=industry_analysis,
        competitive_landscape=competitive_landscape,
        market_positioning=market_positioning,
        market_developments=market_developments,
        growth_drivers=growth_drivers,
        market_risks=market_risks,
        bullish_factors=bullish_factors,
        bearish_factors=bearish_factors,
        neutral_factors=neutral_factors,
        market_outlook=market_outlook,
        assumptions=assumptions,
        limitations=limitations,
        unresolved_questions=unresolved_questions,
    )
    return report, warnings
