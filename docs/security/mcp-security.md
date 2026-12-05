# MCP Gateway Security Controls

## 1. Tenant Isolation & PostgreSQL Row-Level Security

Every Phase 4 entity is strictly workspace-scoped with composite foreign keys enforcing same-workspace parent relationships:
- `mcp_tools.(workspace_id, server_id)` references `mcp_servers.(workspace_id, id)`
- `mcp_tool_permissions.(workspace_id, tool_id)` references `mcp_tools.(workspace_id, id)`
- `mcp_credentials.(workspace_id, server_id)` references `mcp_servers.(workspace_id, id)`
- `mcp_executions.(workspace_id, server_id)` and `(workspace_id, tool_id)` reference `mcp_servers` and `mcp_tools`
- `mcp_servers.(workspace_id, fallback_server_id)` references `mcp_servers.(workspace_id, id)`

All five tables have PostgreSQL `ENABLE` + `FORCE ROW LEVEL SECURITY` policies evaluated against `current_setting('app.current_workspace_id', true)`. Direct runtime queries without matching workspace context return zero rows.

## 2. Encrypted-at-Rest Credentials & Zero Secret Exposure

- Provider credentials submitted to `POST /api/v1/mcp/credentials` are encrypted using **AES-256-GCM** with a random 96-bit nonce and a 256-bit key derived via **HKDF-SHA256** from `MCP_CREDENTIAL_ENCRYPTION_KEY`.
- Rotation (`POST /credentials/{id}/rotate`) re-encrypts with a fresh nonce, increments `key_version`, and disconnects active server sessions so updated secrets take effect immediately.
- Revocation (`POST /credentials/{id}/revoke`) sets `is_active = false`, timestamps `revoked_at`, and tears down active sessions.
- Secrets are injected strictly in-memory at connect time (`header`, `env`, or `query`), scrubbed from gateway exceptions/results (`[REDACTED]`), omitted from `MCPCredentialResponse`, redacted from `MCPServerResponse.connection_config`, and filtered from `audit_logs` and `mcp_executions` metadata.

## 3. Subprocess Least Privilege, Command-Injection & SSRF Controls

- Child `stdio` servers receive a minimal environment allowlist (`PATH`, `TMP`, `PYTHONPATH`, etc.) and explicit server/credential variables — **never** parent application secrets (`DATABASE_URL`, `JWT_SECRET`, `MCP_CREDENTIAL_ENCRYPTION_KEY`).
- Shell binaries, evaluation flags, shell metacharacters, private/link-local SSRF targets (`169.254.169.254`), and unallowlisted remote hosts are blocked prior to persistence and connection.

## 4. Schema Validation, Payload Caps & Untrusted Content Flagging

- Requests and responses exceeding `MCP_MAX_PAYLOAD_BYTES` are rejected (`422` / `502`).
- Inputs are validated against `tool.input_schema` and outputs against `tool.output_schema` via JSON Schema (`jsonschema`).
- External tool payloads are treated as untrusted data and scanned for prompt-injection or script patterns; flagged outputs set `untrusted_content_flagged = true` and populate `security_warnings`.
