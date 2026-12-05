# Phase 3 Data Tenant Isolation & PostgreSQL RLS

## Multi-Layer Isolation Enforcement

1. **Centralized Header Context (`X-Workspace-ID`)**:
   - All Phase 3 workspace-scoped endpoints depend on `require_header_workspace_permission(...)` (`backend/app/api/deps.py`), reusing Phase 2's `get_workspace_context` + `require_csrf` + `set_db_tenant_context`.
   - Unauthorized or non-existent workspace IDs fail closed with `403 workspace_access_denied`.
2. **PostgreSQL Row-Level Security (`FORCE ROW LEVEL SECURITY`)**:
   - Enabled and forced on all 10 Phase 3 workspace-owned tables: `evidence_records`, `companies`, `securities`, `financial_statements`, `financial_metrics`, `market_data`, `economic_indicators`, `portfolios`, `portfolio_holdings`, and `ingestion_records`.
   - Runtime queries connect as the non-superuser `NOBYPASSRLS` role `finpilot_app`.
   - All `SELECT`, `INSERT`, `UPDATE`, and `DELETE` policies enforce:
     `NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid`.
3. **Database-Level Composite Foreign Keys**:
   - Parent tables expose `UNIQUE (workspace_id, id)`.
   - Child tables use composite FKs `(workspace_id, parent_id) -> parent(workspace_id, id)`, preventing a Workspace A portfolio from holding a Workspace B security or a Workspace A statement from linking Workspace B evidence even under raw SQL.
4. **Connection Pool Safety**:
   - `set_db_tenant_context` uses `set_config(..., is_local=true)` (`SET LOCAL`), verified with a `pool_size=1` async engine to ensure zero tenant context leakage across reused pooled connections.
