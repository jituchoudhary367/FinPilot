# Market Research Agent

## Responsibilities

Analyzes company overview, business model, industry environment, competitor positioning, market disclosures, and realized market price/volatility series strictly from workspace records and authorized MCP tools.

## Data Dependencies & MCP Tool Permissions

- **Workspace DB Data**: `Company`, `Security`, `MarketData`, `EvidenceRecord`, `Source`.
- **Allowed MCP Tools**: `fetch_market_quote`, `fetch_company_profile`, `fetch_price_history`, `get_financial_quote`.
- **Prompt Version**: `2026.12.v1` (`MARKET_RESEARCH_SYSTEM_PROMPT`).

## Schema (`MarketResearchReport`)

Emits `company_overview`, `business_model`, `industry_analysis`, `competitive_landscape`, `market_positioning`, `market_developments`, `growth_drivers`, `market_risks`, `bullish_factors`, `bearish_factors`, `neutral_factors`, `market_outlook`, `findings`, `evidence_references`, `assumptions`, `limitations`, and `unresolved_questions`.

## Methodologies & Limitations

- Computes total return, 5-day and 20-day moving averages, annualized sample volatility (`std * sqrt(252)`, marked unavailable under 5 return intervals), and peak-to-trough max drawdown deterministically.
- Flags stale disclosures older than 180 days, preserves conflicting positive and negative disclosures without suppression, and marks missing competitor market share or growth data `unavailable`.
