# Claim & Evidence Verification Methodology

`ClaimVerificationEngine` (`backend/app/verification/service.py`) extracts structured claims across specialist `findings`, `financial_ratios`, `portfolio_analysis`, and `assumptions`, then runs four deterministic stages:

1. **Stage 1 — Reference & Ownership Validation**: Confirms referenced `evidence_id` and `calculation_id` exist within the active workspace via RLS-scoped queries.
2. **Stage 2 — Deterministic Numerical Verification**: Compares extracted financial ratios and portfolio HHI against persisted Phase 5 `CalculationRecord` rows or recomputes via Phase 5 `CALCULATION_REGISTRY` (`evaluate_phase5_ratio`) using `Decimal` math (`2%` relative / `0.0005` zero tolerance). Enforces `TOTAL_DEBT` vs `TOTAL_LIABILITIES` distinction.
3. **Stage 3 — Source & Freshness Verification**: Inspects `Source.provider_code`, `trust_tier`, `publication_date` (`30` days market, `450` days fundamentals), and Phase 5 `ReconciliationRecord` conflict statuses.
4. **Stage 4 — Semantic Support & Status Assignment**: Assigns `VERIFIED`, `PARTIALLY_VERIFIED`, `UNSUPPORTED`, `CONTRADICTED`, `UNVERIFIABLE`, or `NOT_APPLICABLE`. Unverified or missing-evidence interpretive claims stay `UNVERIFIABLE` and are never inflated to `VERIFIED`.

Results persist per QA report in `claim_verifications` (`GET /api/v1/research/{research_id}/claims` & `/verification`).
