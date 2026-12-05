# End-to-End Evidence Provenance & Data Lineage

FinPilot connects Phase 3 (`sources`, `evidence_records`, `financial_statements`, `financial_metrics`, `market_data`, `economic_indicators`), Phase 4 (`mcp_executions`, `mcp_servers`, `mcp_tools`), and Phase 5 (`raw_data_records`, `data_processing_runs`, `validation_results`, `reconciliation_records`, `calculation_records`) through `data_lineage_links`.

## Lineage Graph

```text
CalculationRecord (e.g., Price-to-Earnings = 15.000000)
  |-- parent_entity_id --> MarketData & FinancialMetric (EARNINGS_PER_SHARE)
        |
        +--> DataLineageLink (transformations: unit scale, sign, FX, mapping)
               |-- raw_record_id -------> RawDataRecord (immutable payload + SHA-256 hash)
               |-- gateway_execution_id -> MCPExecution (server, tool, provider, retrieved_at)
               |-- evidence_id ----------> EvidenceRecord (validated provenance record)
               |-- validation_result_id -> ValidationResult (5 layers executed, errors/warnings)
               |-- reconciliation_id ----> ReconciliationRecord (conflict / restatement rationale)
               |-- source_id ------------> Source (global trust tier & official status)
```

## Lineage Reconstruction (`GET /api/v1/provenance/{entity_type}/{entity_id}`)

Querying `/api/v1/provenance/{entity_type}/{entity_id}` returns the complete ordered set of `lineage_links`, backing `raw_records`, `validation_results`, `reconciliation_records`, `calculations`, `evidence_ids`, `source_ids`, and `gateway_execution_ids`, enabling downstream agents and human reviewers in Phase 6+ to verify:
1. Where every figure originated (`source_id`, `gateway_execution_id`).
2. When it was retrieved (`retrieval_timestamp`) versus published (`publication_date`).
3. Every transformation applied (`transformations` history with rule/normalizer versions).
4. Which validation rules passed or emitted warnings (`validation_results`).
5. Whether the value was restated or flagged in a cross-source conflict (`reconciliation_records`).
