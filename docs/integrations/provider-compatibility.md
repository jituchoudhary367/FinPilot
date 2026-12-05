# Financial Provider Compatibility Matrix

FinPilot distinguishes strictly between adapters verified/tested locally (`VERIFIED`/`TESTED`), adapters implemented for external provider contracts (`IMPLEMENTED`), planned integrations (`PENDING`), and providers blocked by commercial or exchange licensing without an official open MCP interface (`UNSUPPORTED`).

**No live external provider is claimed connected unless end-to-end verified in the target environment.**

## Provider Matrix

| Provider Code | Provider | Category | Trust Tier | Server Type | Transport | Official MCP Available | Status | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `ALPHA_VANTAGE` | Alpha Vantage | Market Data Provider | `tier_2` | `official` | `streamable_http` | Yes (`https://mcp.alphavantage.co/mcp`) | `IMPLEMENTED` | Adapter profile, Streamable HTTP client, credential injection, and rate limiting implemented; live remote execution requires workspace API key and network egress. |
| `SEC_EDGAR` | SEC EDGAR | Official Regulator | `tier_1` | `community_adapter` | `stdio` | No (official REST APIs exist) | `IMPLEMENTED` | Adapter enforces `User-Agent` policy and conservative rate limits; wrapped for future MCP adapter execution. |
| `FRED` | Federal Reserve Economic Data | Central Bank | `tier_1` | `community_adapter` | `stdio` | No (official REST APIs exist) | `IMPLEMENTED` | Adapter profile supports encrypted API key injection and economic data normalization. |
| `WORLD_BANK` | World Bank Open Data | Multilateral Institution | `tier_1` | `internal_adapter` | `stdio` | No (official v2 REST API exists) | `IMPLEMENTED` | Adapter profile supports public indicator lookups without proprietary key dependencies. |
| `IMF` | International Monetary Fund | Multilateral Institution | `tier_1` | `internal_adapter` | `stdio` | No (official DataMapper/SDMX APIs exist) | `IMPLEMENTED` | Adapter profile configured for IMF macro series adapters. |
| `RBI` | Reserve Bank of India | Central Bank | `tier_1` | `internal_adapter` | `stdio` | No | `PENDING` | No universal official developer MCP server; queued behind standardized DBIE publication adapter. |
| `NSE` | National Stock Exchange of India | Exchange | `tier_1` | `internal_adapter` | `streamable_http` | No | `UNSUPPORTED` | No official public MCP server; automated equity feed redistribution requires commercial exchange licensing. |
| `BSE` | BSE India | Exchange | `tier_1` | `internal_adapter` | `streamable_http` | No | `UNSUPPORTED` | No official public MCP server; institutional market data feed licensing required. |

This matrix is also exposed live per workspace via `GET /api/v1/mcp/telemetry` (`provider_matrix`).

## Verification Coverage in Phase 4

All protocol flows (`stdio` and `streamable_http` connections, discovery, SHA-256 schema drift detection, AES-256-GCM credential rotation/revocation, RBAC, Investment Committee deny policy, PostgreSQL RLS, timeouts, bounded retries, circuit breaker transitions, explicit fallback attribution, Redis caching, Redis outage resilience, and schema validation) are exercised against real protocol-compliant `FastMCP` test servers in `backend/tests/test_phase4_*.py`.
