# Deterministic Financial Calculation Engine

FinPilot calculates financial ratios and valuation metrics using deterministic `Decimal` arithmetic (`ROUND_HALF_UP`, 6 decimal places) inside `app/processing/calculations/`, strictly independent of LLM reasoning.

## Implemented Formulas (`FORMULA_VERSION = 2026.12.v1`)

| Metric Name | Formula | Unit & Rules |
| :--- | :--- | :--- |
| `gross_profit_margin` | `Gross Profit / Revenue * 100` | `percent`; identical period/currency; rejects zero/negative Revenue. |
| `operating_margin` | `Operating Income / Revenue * 100` | `percent`; identical period/currency; rejects zero/negative Revenue. |
| `net_profit_margin` | `Net Income / Revenue * 100` | `percent`; identical period/currency; rejects zero/negative Revenue. |
| `return_on_assets` | `Net Income / Average Total Assets * 100` | `percent`; requires distinct opening & closing balance sheets (`opening.period_end < closing.period_end`). |
| `return_on_equity` | `Net Income / Average Shareholders' Equity * 100` | `percent`; requires distinct opening & closing balance sheets. |
| `current_ratio` | `Current Assets / Current Liabilities` | `ratio`; identical period/currency. |
| `quick_ratio` | `(Current Assets - Inventory - Prepaid Expenses) / Current Liabilities` | `ratio`; supports `standard` and `acid_test` (`(CA - Inventory) / CL`) variants. |
| `debt_to_equity` | `Total Debt / Shareholders' Equity` | `ratio`; strictly rejects `TOTAL_LIABILITIES` substitution. |
| `debt_to_assets` | `Total Debt / Total Assets` | `ratio`; strictly requires `TOTAL_DEBT`. |
| `asset_turnover` | `Revenue / Average Total Assets` | `ratio`; requires opening & closing `TOTAL_ASSETS`. |
| `free_cash_flow` | `Operating Cash Flow - Capital Expenditure` | `currency`; documents `|CapEx|` handling if outflow-signed negative input provided. |
| `earnings_per_share` | `Net Income / Shares Outstanding` | `currency`; matching period bounds, positive share count. |
| `price_to_earnings` | `Market Close Price / Earnings Per Share` | `ratio`; requires validated `MarketData` timestamp `>= eps.period_end`, matching currency, positive EPS. |

## Error & Integrity Guarantees

- Missing inputs return `unavailable`; zero denominators return `zero_denominator`; period mismatches return `incompatible_periods`; currency mismatches return `currency_mismatch`; negative EPS or negative denominators return `invalid_input`.
- Only observations backed by `"validated"` `evidence_records` can participate in `POST /api/v1/calculations`.
- Arbitrary dynamic expression evaluation is prohibited; only versioned formulas in `CALCULATION_REGISTRY` execute.
