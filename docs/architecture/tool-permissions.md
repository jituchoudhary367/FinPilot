# MCP Tool Governance & Agent Authorization

FinPilot enforces multi-layered authorization before any external MCP tool can be invoked.

## Layer 1 — Workspace RBAC Permissions

Phase 4 introduces three workspace permissions in `app/core/permissions.py`:
- **`mcp:read`** (`owner`, `admin`, `member`, `viewer`): View registered servers, health, discovered tools, permission grants, execution logs, and telemetry.
- **`mcp:execute`** (`owner`, `admin`, `member`): Invoke approved MCP tools through `POST /api/v1/mcp/execute`.
- **`mcp:manage`** (`owner`, `admin`): Register/update/connect/disconnect servers, run discovery, approve/disable tools, manage agent tool permissions, and store/rotate/revoke encrypted credentials.

Viewers and Members cannot view credential metadata or mutate MCP governance policies.

## Layer 2 — Tool Approval & Read-Only Enforcement

1. **Default-Deny Discovery**: Newly discovered tools are persisted with `approval_status = "discovered"` and `is_enabled = false`.
2. **Read-Only Phase 4 Mandate**: Tools annotated `destructiveHint = True` or `readOnlyHint = False` (or write-prefixed operations) are classified `access_mode = "write"`. Both `approve_mcp_tool` and `execute_mcp_tool` reject external `write` tools with HTTP `403` (`external_write_tool_forbidden`).
3. **Schema Drift Lock**: If a tool's `schema_fingerprint` changes during `discover`, its status transitions to `schema_changed` and `is_enabled` resets to `false`. Execution fails with HTTP `403` (`mcp_tool_schema_changed`) until re-approved.

## Layer 3 — Explicit Agent / Service Grants & Investment Committee Restriction

- Each agent/service identity requires an explicit enabled `MCPToolPermission` row binding `(workspace_id, agent_identity, tool_id)`.
- **Investment Committee Restriction**: Any caller identity matching `investment_committee*` or `ic_agent*` is rejected at both `POST /api/v1/mcp/permissions` and `POST /api/v1/mcp/execute` (`403`, `investment_committee_external_mcp_forbidden`) and recorded in `audit_logs` and `mcp_executions`. Investment Committee workflows in future phases will synthesize verified internal workspace research rather than fetching live unvetted external feeds directly.
