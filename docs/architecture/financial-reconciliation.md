# Financial Data Reconciliation Policy

Multiple financial sources or amended regulatory filings frequently report observations for the same `(company_id, metric_code, reporting_period)`. Phase 5 reconciles observations cleanly inside `app/processing/reconciliation/`.

## Core Reconciliation Principles (`RECONCILIATION_RULE_VERSION = 2026.12.v1`)

1. **Comparability First (`comparator.py`)**: Two observations are compared only if `reporting_period_type`, `period_start`, `period_end`, `currency`, and `unit` match. Incompatible observations emit `incompatible_comparison` rather than forcing false comparisons.
2. **Zero Blind Overwriting or Averaging**: FinPilot never averages competing numbers to synthesize consensus and never blindly lets a Tier 1 provider overwrite an incompatible or discrepant observation.
3. **Restatement Detection**: When a subsequent filing from the **same** `source_id` updates a metric value (for example, `10-K/A` amended filing or later `publication_date`), reconciliation emits `restated`, preserves the prior value snapshot inside `reconciliation_records.comparison_criteria` alongside immutable versioned `raw_data_records` (`supersedes_raw_record_id`), and records full rationale.
4. **Cross-Source Conflict Preservation**: When distinct `source_id` records report differing figures exceeding `0.0001` epsilon for the same entity and period, reconciliation emits `unresolved_conflict` with `selected_observation_id = null`, preserving **both** `financial_metrics` rows (keyed by distinct `source_id`) for explicit inspection at `GET /api/v1/reconciliation/conflicts`.
