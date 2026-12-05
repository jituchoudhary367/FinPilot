# Evidence & Provenance Registry

## Overview

`evidence_records` (`backend/app/models/evidence.py`) records the supporting artifact and retrieval context behind financial statements, metrics, market observations, economic indicators, and company disclosures inside a workspace.

## Lifecycle & Validation States

| State | Meaning | Allowed on `POST /evidence` |
|---|---|---|
| `unverified` | Metadata captured without verification | Yes |
| `retrieved` | Artifact retrieved at `retrieval_timestamp` with `source_id` | Yes (default) |
| `validated` | Verified against `content_hash` + content backing | **No** (requires `POST /api/v1/evidence/{id}/validate`) |

### Verification Enforcement
- Attempting to create an evidence record directly with `validation_status = "validated"` is rejected (`422`).
- Promoting an evidence record to `validated` via `POST /api/v1/evidence/{evidence_id}/validate` requires:
  1. Stored `content_hash` and stored content backing (`content_reference` or `excerpt`).
  2. Constant-time `expected_content_hash` verification (`409 evidence_hash_mismatch` on mismatch).
- `publication_date` (when the source published the material) and `retrieval_timestamp` (UTC timestamp when FinPilot captured it) are stored in separate columns alongside `filing_date` on `financial_statements`.

## Cross-Workspace Provenance Integrity

Every workspace-owned observation (`financial_statements`, `financial_metrics`, `market_data`, `economic_indicators`) references `evidence_records` using a **composite foreign key `(workspace_id, evidence_id)`** (`ON DELETE RESTRICT`), making cross-tenant evidence links impossible at both the service and PostgreSQL database layers.
