# Agent Execution Security & Tenant Isolation

## Tenant & Database Isolation

- All 10 workflow execution and trace tables (`research_runs`, `workflow_plans`, `workflow_executions`, `workflow_tasks`, `workflow_dependencies`, `agent_executions`, `agent_outputs`, `workflow_events`, `execution_checkpoints`, `llm_execution_records`) carry `workspace_id`, composite `UNIQUE (workspace_id, id)` keys, composite foreign keys `(workspace_id, ...)` between sibling workflow entities and `companies`/`portfolios`, and PostgreSQL `FORCE ROW LEVEL SECURITY` bound to `app.current_workspace_id`.
- `workflow_events`, `execution_checkpoints`, and `llm_execution_records` allow only `SELECT` and `INSERT` for the runtime `finpilot_app` role (append-only auditability).
- `OutputCollector` rejects any `AgentOutput` referencing an `evidence_id` or `calculation_id` outside the active workspace (`AUTHORIZATION_ERROR`).

## RBAC & Least-Privilege Tool Access

- Permissions enforced on REST endpoints: `research:read`, `research:manage`, `research:cancel`, `agent:read`, `agent:manage`.
- Every agent executes external tools solely through `AgentMCPBridge` -> Phase 4 `execute_mcp_tool`, subject to per-agent capability allowlists (`allowed_tool_names`), server approval status, and `MCPToolPermission` grants.
- **`InvestmentCommitteeAgent` Isolation**: Restricted at registration (`is_restricted_external_tools=True`, empty `allowed_tool_names`), `BaseResearchAgent.validate_input`, `AgentMCPBridge.invoke_tool`, and Phase 4 MCP Gateway (`is_restricted_investment_committee_agent`), preventing direct external tool invocation.

## Secret Scrubbing & Untrusted Data Guardrails

- `scrub_sensitive_data` redacts sensitive keys before persisting `research_context`, `input_payload`, `raw_payload`, `execution_metadata`, and `workflow_events`.
- External MCP outputs and incoming user queries are scanned for prompt-injection / active-script markers and treated strictly as untrusted data (flagged in `validation_warnings`, never executed as instructions or arbitrary code).
- Explicit model/provider fallback (`LLMProviderRegistry`) is strictly opt-in (`LLM_ALLOW_FALLBACK`) and always recorded on `LLMExecutionRecord` (`fallback_used`, `fallback_from_provider`, `fallback_from_model`).
