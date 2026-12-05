# MCP Server Registry & Connection Lifecycle

Every external MCP server in FinPilot is registered explicitly inside a workspace via the `mcp_servers` table and managed by `MCPConnectionManager`.

## Server Classification

- **`server_type`**: `official`, `community_adapter`, or `internal_adapter`.
- **`transport_type`**: `stdio` (subprocess via `StdioServerParameters` and `stdio_client`) or `streamable_http` (via `httpx.AsyncClient` and `streamable_http_client`).
- **`trust_tier`**: Aligned with Phase 3 `sources` registry (`tier_1`, `tier_2`, `tier_3`), with optional `source_id` linkage.

## Transport Security Validation

Before persisting or connecting to any MCP server (`validate_server_connection_config`):
- **`stdio` transport**: Rejects shells (`sh`, `bash`, `cmd`, `powershell`), arbitrary filesystem executable paths, inline evaluation flags (`-c`, `-e`, `--eval`), and shell metacharacters. Restricts execution to `MCP_ALLOWED_STDIO_EXECUTABLES` running modules inside `MCP_ALLOWED_STDIO_SCRIPT_PREFIXES`.
- **`streamable_http` transport**: Requires `https://` URLs (allowing `http://` only for explicitly allowlisted localhost development/test hosts) whose hostnames appear in `MCP_ALLOWED_REMOTE_HOSTS`, blocking cloud metadata/private SSRF destinations such as `169.254.169.254`.

## Connection Lifecycle & Session Recovery

1. **Connect (`POST /api/v1/mcp/servers/{server_id}/connect`)**: Decrypts active credentials in-memory, spawns a dedicated session-owner task, initializes the MCP `ClientSession`, and marks `status = "connected"` and `health_status = "healthy"`.
2. **Discover (`POST /api/v1/mcp/servers/{server_id}/discover`)**: Calls `session.list_tools()`, computes deterministic SHA-256 `schema_fingerprint` hashes over `(inputSchema, outputSchema)`, creates newly seen tools as `discovered` (`is_enabled = false`), flags previously unseen removals as `is_available = false`, and marks drifted tools `schema_changed` (`is_enabled = false`).
3. **Health & Unexpected Exit Recovery (`GET /api/v1/mcp/servers/{server_id}/health`)**: Reports live protocol session connectivity, discovered tool count, circuit breaker state (`closed`, `open`, `half_open`), failure counter, and last error. If a child process or stream dies unexpectedly, stale handles are pruned and subsequent calls reconnect cleanly.
4. **Disconnect & Shutdown (`POST /api/v1/mcp/servers/{server_id}/disconnect`)**: Cleanly unwinds `ClientSession` and transport scopes. Application shutdown awaits `MCPConnectionManager.shutdown_all()` so no zombie MCP subprocesses remain.
