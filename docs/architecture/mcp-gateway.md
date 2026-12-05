# Centralized MCP Gateway Architecture

FinPilot Phase 4 introduces the **Centralized MCP Gateway**, establishing a single controlled, workspace-isolated boundary between future FinPilot agents/services and external Model Context Protocol (MCP) tools and financial data providers.

## Architectural Role

```text
Future FinPilot Agents / Authorized Callers
  |
  v
POST /api/v1/mcp/execute (RBAC: mcp:execute + Workspace Context + CSRF)
  |
  v
MCP Execution Service
  |-- Policy & Governance Checks (Investment Committee deny, read-only, approved, explicit permission)
  |-- Input Validation (MCP_MAX_PAYLOAD_BYTES + JSON Schema)
  |-- Policy-Aware Redis Cache (finpilot:mcp:cache:<ws>:<provider>:<tool>:<args_hash>)
  |-- Workspace / Server Rate Limiter (Redis + InMemory fallback)
  |-- Circuit Breaker (CLOSED -> OPEN -> HALF_OPEN -> CLOSED) + Explicit Fallback
  |
  v
MCPConnectionManager (Official mcp Python SDK: ClientSession, stdio_client, streamable_http_client)
  |
  v
External / Adapter MCP Servers (SEC EDGAR, FRED, Alpha Vantage, World Bank, IMF, Mock)
```

## Key Design Decisions

1. **Official `mcp` SDK Integration**: Uses `mcp.ClientSession`, `mcp.client.stdio.stdio_client`, and `mcp.client.streamable_http.streamable_http_client`. Each managed session runs inside a dedicated asyncio owner task so AnyIO transport/client cancel scopes enter and exit in the same task cleanly across HTTP requests and shutdown.
2. **Default-Deny Tool Governance**: Discovered tools start in `approval_status = "discovered"` with `is_enabled = false`. Every schema fingerprint change transitions tools to `schema_changed` and disables execution until re-approved.
3. **Standardized Execution Envelope**: Every execution returns `MCPExecuteResponse` carrying `execution_id`, `server_id`, `tool_id`, `provider_code`, `status`, `result`, `source_metadata` (including `original_provider_code` and `fallback_used`), `retrieved_at`, `duration_ms`, `validation_status`, `cache_status`, and structured errors.
4. **PostgreSQL Row-Level Security (RLS)**: All five Phase 4 tables (`mcp_servers`, `mcp_tools`, `mcp_tool_permissions`, `mcp_credentials`, `mcp_executions`) carry composite `(workspace_id, ...)` foreign keys and `FORCE ROW LEVEL SECURITY` scoped to `app.current_workspace_id`.

## API Surface (`/api/v1/mcp`)

| Group | Endpoints |
| :--- | :--- |
| Server Registry & Lifecycle | `POST /servers`, `GET /servers`, `GET /servers/{id}`, `PATCH /servers/{id}`, `POST /servers/{id}/connect`, `POST /servers/{id}/disconnect`, `GET /servers/{id}/health`, `POST /servers/{id}/discover` |
| Tool Governance | `GET /tools`, `GET /tools/{id}`, `POST /tools/{id}/approve`, `POST /tools/{id}/disable` |
| Tool Permissions | `GET /permissions`, `POST /permissions`, `PATCH /permissions/{id}`, `DELETE /permissions/{id}` |
| Encrypted Credentials | `GET /credentials`, `POST /credentials`, `POST /credentials/{id}/rotate`, `POST /credentials/{id}/revoke` |
| Execution & Telemetry | `POST /execute`, `GET /executions`, `GET /executions/{id}`, `GET /telemetry` |
