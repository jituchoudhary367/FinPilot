# Financial Data Processing Engine Architecture

FinPilot Phase 5 implements an auditable, deterministic financial data processing pipeline transforming raw external disclosures obtained exclusively through the Phase 4 **Centralized MCP Gateway** into normalized, validated, reconciled, and lineage-backed domain records.

## Pipeline Architecture

```text
Approved Phase 4 MCP Gateway (execute_mcp_tool)
  |
  v
Stage 1: Acquisition & Immutable Preservation (raw_data_records + evidence_records)
  |
  v
Stage 2: Domain/Provider Extraction & Structural Parsing (SEC / Financial / Market / Economic)
  |
  v
Stage 3: Deterministic Normalization (Metric Mapping, Decimal, Units, FX Currency, Periods, Signs)
  |
  v
Stage 4: Layered Data Quality Validation (Schema, Financial, Period, Consistency, Provenance)
  |
  v
Stage 5: Financial Reconciliation & Verified Persistence (financial_statements, financial_metrics, market_data, economic_indicators)
  |
  v
Deterministic Calculation Engine & Provenance Lineage Registry (calculation_records, data_lineage_links)
```

## Processing Lifecycle & Idempotency

- Runs track lifecycle statuses on `data_processing_runs`: `received`, `stored`, `extracting`, `extracted`, `normalizing`, `normalized`, `validating`, `validated`, `requires_review`, `failed`.
- Every stage persists its own `data_processing_stages` telemetry row (`records_in`, `records_out`, `records_failed`, `stage_output`, `error_details`).
- `POST /api/v1/data-processing/runs` enforces `(workspace_id, idempotency_key)` uniqueness, deterministically deriving SHA-256 keys from inputs when omitted so repeat submissions replay without duplicating records (`HTTP 200`, `idempotent_replay=true`).
- Previously `failed` runs with a given key can be safely re-executed; raw responses remain immutable (`raw_data_records` allows only `SELECT` and `INSERT` for the runtime PostgreSQL role `finpilot_app`, with revisions versioned via `supersedes_raw_record_id`).

## Known Limitations (Phase 5 Scope)

- Pipeline execution runs synchronously inside API transactions; Phase 6 will invoke `execute_processing_run` through durable background jobs.
- Cross-currency historical normalization requires an explicit `ExchangeRateSpec` (source, observation date, methodology) and does not yet query live FX rates automatically.
