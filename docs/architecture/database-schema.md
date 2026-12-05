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
