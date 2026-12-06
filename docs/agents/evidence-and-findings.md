# Evidence Provenance & Shared Finding Model

All specialized agents produce `AgentFinding` entries constructed via `build_finding(...)` (`app/agents/shared/findings.py`).

## Standardized Fields

- `finding_id`, `research_id`, `agent_id`, `finding_type` (category), `title`, `statement` (claim)
- `claim_type` (`ClaimType`): `observed_fact`, `derived_metric`, `interpretation`, `assumption`, `scenario`, `unverified_claim`
- `evidence_refs`, `metric_refs`, `calculation_refs`
- `reporting_period`, `source_publication_date`, `retrieval_timestamp`
- `rationale`, `confidence`, `limitations`

## Provenance Enforcement Rules

- Claims tagged `observed_fact` with empty `evidence_refs` are automatically downgraded to `unverified_claim` with capped confidence (`<= 0.35`) and an explicit limitation.
- Claims tagged `derived_metric` without `calculation_refs` or `metric_refs` are similarly downgraded to `unverified_claim`.
- `InvestmentCommitteeAgent` cross-checks duplicate `evidence_id` usage across upstream agents so shared citations cannot count as independent corroboration.
