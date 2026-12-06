# Structured Report Generation & Versioning

FinPilot transforms completed multi-agent workflows into persisted, immutable, versioned Research Reports (`POST /api/v1/reports/generate`).

## Deterministic Synthesis Contract

`backend/app/reports/generator.py` (`build_report_from_research`) assembles all 13 structured sections strictly from persisted Phase 3–8 tables (`ResearchRun`, `AgentOutputRecord`, `ResearchQAReport`, `QualityGateOutcome`, `ClaimVerificationRecord`, `Company`, `Security`, `Portfolio`, `EvidenceRecord`, `Source`, `FinancialMetric`, `MarketData`, and `EconomicIndicator`). No numbers or narrative claims are invented at report assembly time.

## Immutability, Idempotency & QA Modes

- **Idempotency**: Supplying `idempotency_key` ensures repeat requests return the existing `ResearchReportVersion` rather than duplicating snapshots.
- **Immutable Versioning**: Passing `force_new_version: true` increments `latest_version` (`v1`, `v2`, ...) while keeping prior `ResearchReportVersion` rows and SHA-256 `content_hash` digests unchanged.
- **QA Diagnostic Gate**:
  - When Phase 8 Research QA status is `passed` or `passed_with_warnings`, `generation_mode` is set to `"standard"` and `is_approved_for_export` is `true`.
  - When QA status is `failed`, `generation_mode` is `"diagnostic_draft"`, `is_approved_for_export` is `false`, and a blocking diagnostic banner is embedded in the report metadata.
