# Agent Input, Output, and Context Contracts

## `ResearchContext` (Immutable Snapshot)

- Defined in `app/schemas/orchestration.py` with `ConfigDict(frozen=True)`.
- Binds `workspace_id`, `run_id`, `correlation_id`, `context_version`, `initiated_by_user_id`, `query`, `research_category`, optional `target_company_id` / `target_portfolio_id`, `tickers`, `evidence_ids`, `calculation_ids`, and `ExecutionBudget`.
- Automatically scrubs sensitive markers (`api_key`, `password`, `token`, `secret`, `credential`, `authorization`, `cookie`, `private_key`, `encryption_key`) to `[REDACTED]`.

## `AgentInput`

- Carries validated workspace/task/attempt identifiers, immutable `ResearchContext`, upstream `UpstreamOutputSummary` payloads from completed DAG predecessors, capability allowlist (`allowed_tools`), explicit `timeout_seconds`, scrubbed `input_parameters`, and optional `mcp_tool_requests`.

## `AgentOutput`

- Strictly separates verified/observed structure from uncertainty:
  - `summary`: non-blank concise summary.
  - `findings`: typed `AgentFinding` items linked to `evidence_refs` and `calculation_refs`.
  - `assumptions`: explicit analytical/runtime assumptions.
  - `limitations`: explicit scope boundaries.
  - `unresolved_questions`: explicit gaps; missing workspace evidence MUST be surfaced rather than claiming absence of risk or negative factors.
  - `evidence_refs` & `calculation_refs`: workspace-verified provenance identifiers.
  - `confidence_score` (0.0–1.0) & `confidence_rationale`.
