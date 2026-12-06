# Database Schema & Entity Relationship Model

## Entity Relationship Diagram

```mermaid
erDiagram
    workspaces ||--o{ companies : owns
    workspaces ||--o{ securities : owns
    workspaces ||--o{ financial_statements : owns
    workspaces ||--o{ financial_metrics : owns
    workspaces ||--o{ market_data : owns
    workspaces ||--o{ economic_indicators : owns
    workspaces ||--o{ portfolios : owns
    workspaces ||--o{ portfolio_holdings : owns
    workspaces ||--o{ evidence_records : owns
    workspaces ||--o{ ingestion_records : owns

    companies ||--o{ securities : issues
    companies ||--o{ financial_statements : reports
    companies ||--o{ financial_metrics : reports
    financial_statements ||--o{ financial_metrics : contains
    securities ||--o{ market_data : prices
    portfolios ||--o{ portfolio_holdings : holds
    securities ||--o{ portfolio_holdings : held_in

    sources ||--o{ evidence_records : supplies
    sources ||--o{ financial_statements : attributes
    sources ||--o{ financial_metrics : attributes
    sources ||--o{ market_data : attributes
    sources ||--o{ economic_indicators : attributes
    sources ||--o{ ingestion_records : targets

    evidence_records ||--o{ financial_statements : supports
    evidence_records ||--o{ financial_metrics : supports
    evidence_records ||--o{ market_data : supports
    evidence_records ||--o{ economic_indicators : supports
```

## Tables Created in Migration `0003_data_layer_source_registry`

1. **Reference Tables**: `ref_currencies`, `ref_countries`, `ref_exchanges` (FK `ref_countries`), `ref_sectors`, `ref_industries` (FK `ref_sectors`).
2. **`sources`**: Global provider registry (`provider_code` unique, `source_type` check, `trust_tier` check, `is_official_provider`, `is_active`).
3. **`evidence_records`**: Workspace-scoped provenance records (`evidence_type`, `entity_type`, `validation_status`, `publication_date`, `retrieval_timestamp`, `content_hash`, `content_reference`, `excerpt`, `metadata` JSONB).
4. **`companies`**: Unique `(workspace_id, name, country)` + composite `(workspace_id, id)` parent key; FKs to `ref_*`.
5. **`securities`**: Composite FK `(workspace_id, company_id) -> companies(workspace_id, id)`; unique `(workspace_id, ticker, exchange)` and partial unique `(workspace_id, isin) WHERE isin IS NOT NULL`.
6. **`financial_statements`**: Composite FKs to `companies` and `evidence_records`; checks `period_start <= period_end`, `fiscal_year BETWEEN 1900 AND 2100`, and `methodology_notes IS NOT NULL` when `reporting_period_type = 'ttm'`.
7. **`financial_metrics`**: Composite FKs to `companies`, `financial_statements`, and `evidence_records`; `NUMERIC(24, 6)` values; check `currency IS NOT NULL` when `unit = 'currency'`.
8. **`market_data`**: Composite FKs to `securities` and `evidence_records`; OHLC invariants (`low <= open/close <= high`, non-negative prices/volume); unique `(workspace_id, security_id, observation_timestamp, data_frequency, source_id)`.
9. **`economic_indicators`**: Composite FK to `evidence_records`; unique `(workspace_id, indicator_code, geographic_scope, country_code, observation_period, frequency, revision_number, source_id) NULLS NOT DISTINCT` to preserve revision history cleanly.
10. **`portfolios`** & **`portfolio_holdings`**: Composite FKs `(workspace_id, portfolio_id)` and `(workspace_id, security_id)` enforcing same-workspace integrity; `quantity > 0`, `average_purchase_price >= 0`.
11. **`ingestion_records`**: Execution metadata (`status`, `data_type`, `records_processed >= 0`, `records_failed >= 0`, `completed_at >= started_at`).

## Tables Created in Migration `0004_mcp_gateway` & `0005_financial_processing`

12. **MCP Gateway (`0004`)**: `mcp_servers`, `mcp_tools`, `mcp_tool_permissions`, `mcp_credentials`, and `mcp_executions` (workspace-scoped with `FORCE ROW LEVEL SECURITY`).
13. **`raw_data_records`**: Append-only immutable raw payloads captured strictly from the MCP Gateway (`SELECT, INSERT` only for `finpilot_app`), SHA-256 `content_hash`, UTC `retrieval_timestamp`, self-referential `supersedes_raw_record_id`, composite FKs to `evidence_records`, `mcp_servers`, and `mcp_tools`.
14. **`data_processing_runs`** & **`data_processing_stages`**: Idempotent (`workspace_id, idempotency_key`) pipeline run state and ordered stage telemetry (`records_in`, `records_out`, `records_failed`, `stage_output`).
15. **`validation_results`**: Layered validation audit outcomes (`pending`, `valid`, `valid_with_warnings`, `invalid`, `requires_review`) with executed rule names, errors, warnings, unresolved issues, and pre-promotion `observation_snapshot`.
16. **`reconciliation_records`**: Competing observation comparisons (`no_conflict`, `resolved`, `restated`, `unresolved_conflict`, `incompatible_comparison`), rationale, and preserved historical values.
17. **`calculation_records`**: Deterministic `Decimal` calculation outputs (`NUMERIC(24, 6)`), formula versions, input observation IDs/values/units/periods, and warnings.
18. **`data_lineage_links`**: Complete upstream graph connecting domain observations and calculations back to `raw_data_records`, `validation_results`, `reconciliation_records`, `evidence_records`, `mcp_executions`, and `sources`.

## Tables Created in Migration `0006_agent_runtime_orchestrator`

19. **`agent_registrations`**: Global versioned registry (`agent_type, version` unique) seeded with the six canonical specialist/committee agents, capability metadata, tool allowlists, default timeouts, retry caps, and external-tool restriction flags.
20. **`research_runs`**: Workspace-scoped workflow runs (`workspace_id, idempotency_key` unique), composite FKs to `companies` and `portfolios`, immutable scrubbed `research_context` snapshot, `execution_budget`, 16-state status constraint, and error/cancellation tracking.
21. **`workflow_plans`**: Versioned execution plan (`selected_agents`, `skipped_agents`, `selection_rationale`, `dag_definition`, `planner_mode`) linked to `research_runs`.
22. **`workflow_executions`**: Runtime execution record tracking `status`, concurrency cap, active/total/completed/failed/skipped step counters, aggregated prompt/completion tokens, estimated cost USD, `correlation_id`, and `deadline_at`.
23. **`workflow_tasks`** & **`workflow_dependencies`**: Persistent DAG nodes (`task_key`, `is_optional`, `attempt_count`, `max_retries`, `timeout_seconds`, 11-state status check) and directed dependency edges (`required` | `optional`, `upstream_task_id <> downstream_task_id`).
24. **`agent_executions`** & **`agent_outputs`**: Per-attempt execution traces (`task_id, attempt_number` unique) and validated structured outputs (`findings`, `assumptions`, `limitations`, `unresolved_questions`, `evidence_refs`, `calculation_refs`, `confidence_score`, `validation_status`).
25. **`workflow_events`**, **`execution_checkpoints`**, & **`llm_execution_records`**: Append-only (`SELECT, INSERT` only for `finpilot_app` under `FORCE ROW LEVEL SECURITY`) state-transition events, wave recovery checkpoints, and structured LLM telemetry records.
