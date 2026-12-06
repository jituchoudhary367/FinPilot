# Financial Research Safety Policies

All safety policies are versioned (`2026.12.v1`), stored in `guardrail_policy_versions`, managed by `GuardrailPolicyRegistry`, and exposed via `GET /api/v1/guardrails/policies`.

| Policy ID | Category | Core Enforcements |
|---|---|---|
| `POL-EVIDENCE-GROUNDING` | `evidence_grounding` | Workspace evidence & calculation ownership, reject unknown/foreign IDs, block ungrounded `observed_fact`/`derived_metric` findings |
| `POL-FINANCIAL-INTEGRITY` | `financial_integrity` | Deterministic Phase 5 ratio verification, unit/currency/period boundaries, `TOTAL_DEBT` vs `TOTAL_LIABILITIES` distinction, explicit scenario labeling |
| `POL-CONFIDENCE-UNCERTAINTY` | `confidence_uncertainty` | Prohibits `confidence_score > 0.85` without evidence refs; rejects arbitrary calibrated certainty claims |
| `POL-ADVICE-TRADING` | `advice_trading_boundaries` | Blocks live brokerage orders, trading directives, guaranteed returns, and `is_investment_advice=True` |
| `POL-TRANSPARENCY-DISCLOSURE` | `transparency_disclosure` | Requires explicit limitations/unresolved questions when gaps exist and non-advisory committee disclaimers |
| `POL-TOOL-ACCESS-SECURITY` | `tool_access_security` | Enforces MCP capability allowlists, Investment Committee external-tool deny, and prompt-injection quarantine |
