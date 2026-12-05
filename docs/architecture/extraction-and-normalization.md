# Extraction, Canonical Metric Mapping & Normalization

## Provider & Domain Extractors

| Domain | Extractor | Supported Structures & Rules |
| :--- | :--- | :--- |
| `sec_financials` | `SECExtractor` | Official SEC CompanyFacts (`facts.<namespace>.<concept>.units.<unit>`) and normalized SEC fact arrays. Preserves `cik`, `accession_number`, `form_type`, `filing_date`, `frame`, `taxonomy_tag`, and flags non-standard namespaces (`not in {us-gaap, ifrs-full, dei, srt}`) with `is_company_extension = true`. |
| `financial_statements` | `FinancialStatementExtractor` | Generic structured statement line items (`line_items`/`items`). Never fabricates missing fields; captures malformed records in `record_errors`. |
| `market_data` | `MarketDataExtractor` | OHLCV bars (`bars`/`observations`) preserving `open`, `high`, `low`, `close`, `adjusted_close`, `volume`, `currency`, `frequency`, and UTC `observation_timestamp`. |
| `economic_data` | `EconomicDataExtractor` | Macroeconomic indicator series (`observations`) preserving `indicator_code`, `country_code`, `geographic_scope`, `observation_period`, `publication_date`, and `revision_number`. |

## Canonical Financial Metric Mapping (`MAPPING_REGISTRY_VERSION = 2026.12.v1`)

`map_financial_metric` classifies metrics deterministically into:
- **`exact` / `synonym`**: Approved standardized taxonomy tags (`us-gaap:Revenues`, `ifrs-full:Revenue`, etc.) or controlled labels/synonyms mapping cleanly to `REVENUE`, `COST_OF_REVENUE`, `GROSS_PROFIT`, `OPERATING_INCOME`, `NET_INCOME`, `TOTAL_ASSETS`, `CURRENT_ASSETS`, `TOTAL_LIABILITIES`, `CURRENT_LIABILITIES`, `SHAREHOLDERS_EQUITY`, `INVENTORY`, `PREPAID_EXPENSES`, `CASH_AND_CASH_EQUIVALENTS`, `TOTAL_DEBT`, `OPERATING_CASH_FLOW`, `CAPITAL_EXPENDITURE`, `EARNINGS_PER_SHARE`, `SHARES_OUTSTANDING`.
- **`extension`**: Company-specific taxonomy extensions; preserved without auto-promoting into verified canonical GAAP codes.
- **`ambiguous` / `unmapped`**: Generic or unrecognized concepts (`"income"`, `"debt"`, `"adjusted earnings"`, unknown labels) are flagged for manual review (`REQUIRES_REVIEW`).

## Deterministic Normalization Rules

- **Numeric & Sign Parsing**: Uses exact Python `Decimal`; handles accounting parentheses `(1,250.75)` -> `-1250.75` and explicit `sign_convention = "outflow_positive"` transformations with full audit entries. Never flips signs blindly by metric name.
- **Unit Normalization**: Scales `thousands` (`*1000`), `millions` (`*1000000`), and `billions` (`*1000000000`) to `currency` or `units`, recording exact conversion formulas. Incompatible conversions fail explicitly.
- **Currency Normalization**: Preserves `original_currency` and `normalized_currency` separately. Cross-currency conversion requires an explicit `ExchangeRateSpec` (`rate`, `observation_date`, `source`, `methodology`) within 14 days of period end (unless `explicit_historical_override`).
- **Period Normalization**: Preserves `period_start`, `period_end`, `fiscal_year`, `fiscal_period`, `filing_date`, `publication_date`, and `retrieval_timestamp`. Detects YTD markers (`_YTD`, `6M`, `9M`) and blocks misclassifying YTD or multi-quarter spans as standalone `quarterly` values; never infers fiscal year solely from dates.
