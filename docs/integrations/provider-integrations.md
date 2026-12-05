# Financial Data Provider Integrations

FinPilot accesses external financial data providers exclusively through the **Centralized MCP Gateway** (`backend/app/mcp/adapters.py`) and governed workspace server registrations.

## Adapter Architecture

Each provider profile (`ProviderAdapterProfile`) defines:
- Controlled `provider_code` aligned with the Phase 3 `sources` registry (`ALPHA_VANTAGE`, `SEC_EDGAR`, `FRED`, `WORLD_BANK`, `IMF`, `RBI`, `NSE`, `BSE`).
- `trust_tier` (`tier_1` primary/official/central bank/multilateral vs `tier_2` market data vs `tier_3` supplementary).
- `server_type` (`official`, `community_adapter`, `internal_adapter`) and default `transport_type` (`stdio` or `streamable_http`).
- Mandatory compliance headers (for example, `User-Agent` declaration for SEC EDGAR) and recommended per-minute request ceilings.
- Credential injection targets (`header`, `env`, `query`) backed by AES-256-GCM encrypted `mcp_credentials`.

## Fallback & Source Provenance

When a workspace server configures `fallback_server_id` (within the same workspace and referencing a pre-approved read-only tool on an enabled healthy fallback server), gateway failover preserves **both**:
- `provider_code`: the provider that actually served the fallback response.
- `original_provider_code`: the requested primary provider, with `fallback_used = true` in `MCPSourceMetadata` and `mcp_executions`.

## Scope Boundary (Phase 4)

Phase 4 establishes the integration boundary, adapter profiles, credential encryption, schema validation, and execution reliability controls. Scheduled ingestion workers, domain normalizers, and the six analytical agents will be built atop this gateway in subsequent phases.
