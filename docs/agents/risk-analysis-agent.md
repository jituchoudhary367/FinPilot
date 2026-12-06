# Risk Analysis Agent

## Responsibilities

Combines verified upstream outputs (`FinancialStatementAgent`, `MarketResearchAgent`, `EconomicResearchAgent`, and optional `PortfolioAnalysisAgent`) with risk disclosures to evaluate financial, business, market, regulatory/legal, and macroeconomic risks.

## Explainable Risk Classification (`RISK_SCORING_RULE_VERSION = 2026.12.v1`)

- Controlled severity labels: `LOW`, `MODERATE`, `HIGH`, `CRITICAL`, `INSUFFICIENT_INFORMATION`.
- Explicit pillar weights: `financial=0.30`, `business=0.20`, `market=0.25`, `regulatory=0.10`, `macroeconomic=0.15`.
- Re-normalizes strictly across pillars with valid data when coverage weight `>= 0.30`; returns `INSUFFICIENT_INFORMATION` below `0.30` rather than fabricating numeric risk scores.
- Computes weight sensitivity across `financial_heavy` and `market_heavy` weight vectors.
- Ordinal scores (`1..4`) are deterministic analytical rules, NOT calibrated probabilities of default or loss.

## Allowed MCP Tools & Prompt Version

- **Allowed MCP Tools**: `fetch_market_quote`, `fetch_financial_statements`.
- **Prompt Version**: `2026.12.v1`.
