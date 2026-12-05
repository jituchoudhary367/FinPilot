# Layered Data Quality Validation Engine

Every normalized observation passes through five independent validation layers (`VALIDATOR_VERSION = 2026.12.v1`) before any downstream persistence occurs. Parsing success alone never marks a record validated.

## Validation Layers

1. **Schema Validation (`schema_validator.py`)**: Required fields, supported `MetricUnit` codes, valid ISO reference currencies (`ref_currencies`) & countries (`ref_countries`), market/economic frequencies, and canonical metric mapping classification (`ambiguous`, `unmapped`, `extension` trigger `review`).
2. **Financial Validation (`financial_validator.py`)**: Finite `Decimal` values, prohibited negatives (`REVENUE`, `TOTAL_ASSETS`, `SHARES_OUTSTANDING`, `TOTAL_DEBT`, OHLC prices, `volume`), and metric-unit compatibility.
3. **Period Validation (`period_validator.py`)**: `period_start <= period_end`, cadence duration sanity (`quarterly <= 110 days`), explicit `fiscal_year`, YTD disambiguation, documented TTM methodology, `publication_date` presence, and intra-batch duplicate detection.
4. **Cross-Field Consistency (`consistency_validator.py`)**:
   - Market bars enforce strict OHLC inequalities (`low <= open, close <= high`).
   - Financial statements verify `Assets = Liabilities + Equity` and `Gross Profit = Revenue - Cost of Revenue`. Minor deviations (`> 2%` rounding/presentation tolerance) emit visible **warnings** (`VALID_WITH_WARNINGS`) rather than rejecting valid accounting nuances; severe balance sheet breaks (`> 20%`) reject as `INVALID`.
5. **Provenance Validation (`provenance_validator.py`)**: Verifies active `source_id`, timezone-aware UTC `retrieval_timestamp`, SHA-256 `content_hash` integrity against the stored `payload`, matching Phase 4 `gateway_execution_id` attribution, and workspace-scoped `evidence_id`.

## Validation States & Downstream Gate

| Status | Promoted to Validated Tables? | Meaning |
| :--- | :--- | :--- |
| `valid` | Yes | All 5 layers passed cleanly with zero issues. |
| `valid_with_warnings` | Yes (warnings preserved) | Passed required rules; warnings visible on `validation_results`. |
| `requires_review` | **No** | Unmapped, ambiguous, company-extension, or YTD disambiguation required. |
| `invalid` | **No** | Structural, financial, period, OHLC, or provenance failure. |
| `pending` | **No** | Validation not yet executed. |
