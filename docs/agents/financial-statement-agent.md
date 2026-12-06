# Financial Statement Agent

## Responsibilities

Evaluates verified income statements, balance sheets, cash flows, Phase 5 ratios, historical trends, and earnings quality without fabricating missing inputs.

## Data Dependencies & Phase 5 Integration

- **Workspace DB Data**: `FinancialStatement`, `FinancialMetric`, `CalculationRecord`, `ReconciliationRecord`, `EvidenceRecord`, `Source`.
- **Reused Phase 5 Utilities**: Uses persisted `CalculationRecord`s and `CALCULATION_REGISTRY` functions (`gross_profit_margin`, `operating_margin`, `net_profit_margin`, `return_on_assets`, `return_on_equity`, `current_ratio`, `quick_ratio`, `debt_to_equity`, `debt_to_assets`, `asset_turnover`, `free_cash_flow`).
- **Allowed MCP Tools**: `fetch_financial_statements`, `fetch_company_filings`.
- **Prompt Version**: `2026.12.v1`.

## Schema (`FinancialStatementReport`)

Emits `financial_overview`, `income_statement_analysis`, `balance_sheet_analysis`, `cash_flow_analysis`, `financial_ratios`, `historical_trends`, `profitability_assessment`, `liquidity_assessment`, `leverage_assessment`, `cash_flow_assessment`, `earnings_quality_observations`, `financial_strengths`, `financial_weaknesses`, `financial_findings`, `evidence_references`, `calculations`, `assumptions`, `limitations`, and `unresolved_questions`.

## Guardrails & Limitations

- Never mixes `annual` and `quarterly` periods inside trend or ratio comparisons.
- Never substitutes `TOTAL_LIABILITIES` for missing `TOTAL_DEBT`.
- Preserves `restated` and `unresolved_conflict` reconciliations and evaluates `OCF / Net Income` cash conversion objectively without inferring fraud.
