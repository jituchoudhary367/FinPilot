# Finding & Evidence Exploration

FinPilot enforces end-to-end provenance from qualitative or quantitative report findings back to verified Phase 3/5 source records and deterministic calculations.

## Interactive Inspection Flow

1. **Report Findings (`GET /api/v1/reports/{report_id}/findings`)**: Each `KeyFindingItem` displays its originating specialized agent, verification status (`verified`, `partially_verified`, `unsupported`, `contradicted`, `unverifiable`), reporting period, and counts of attached evidence and calculation references.
2. **Evidence Drawer (`GET /api/v1/findings/{finding_id}/evidence`)**: Selecting **Inspect Evidence** inside `/reports/[reportId]` queries `FindingEvidenceDetailResponse`, displaying the finding statement, linked `calculation_ids`, and metadata for each supporting `EvidenceAppendixItem`.
3. **Full Provenance View (`/evidence/[evidenceId]` & `/data-sources`)**: Clicking into an evidence record opens its SHA-256 `content_hash`, publication date, retrieval timestamp, validation status, source URL, and verified excerpt, while `/data-sources` summarizes registered trusted providers (`Tier 1`, etc.), companies, and workspace evidence records.
