# Multi-Tenant Isolation & PostgreSQL Row-Level Security

## Defense-in-Depth Strategy

FinPilot enforces tenant isolation at two independent layers so a bug in either layer cannot expose cross-tenant data:

1. **Application Layer**:
   - Workspace IDs supplied by clients in URLs are never trusted directly.
   - `get_workspace_context` resolves the `Workspace` and `WorkspaceMembership` for `(workspace_id, authenticated_user_id)` and rejects unauthorized or non-existent workspace IDs identically with `403 workspace_access_denied` (anti-enumeration).
   - Every workspace-scoped database query filters explicitly by the authorized `ctx.workspace.id`.

2. **Database Layer (PostgreSQL RLS)**:
   - Runtime application queries connect using the dedicated **non-superuser, `NOBYPASSRLS`** database role (`APP_DB_USER`, default `finpilot_app`), while Alembic migrations connect as the owner role (`POSTGRES_USER`).
   - `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY` are enabled on `workspaces`, `workspace_memberships`, and `audit_logs`.

## Transaction-Scoped Context & Pool Safety

Tenant context is bound using PostgreSQL transaction-local settings:

```sql
SELECT set_config('app.current_user_id', :uid, true),
       set_config('app.current_workspace_id', :wid, true)
```

Because `is_local = true` (equivalent to `SET LOCAL`), PostgreSQL clears both variables automatically when the transaction commits or rolls back before returning the connection to SQLAlchemy's pool. Automated tests verify with a `pool_size=1` engine that tenant context never leaks across pooled connections.

## RLS Policies Summary

- **`workspace_memberships`** (acyclic policy—never queries `workspaces` to avoid RLS recursion):
  - `SELECT`: Visible if `workspace_id = app.current_workspace_id`, or (when no workspace is selected yet) `user_id = app.current_user_id`.
  - `INSERT` / `UPDATE` / `DELETE`: Allowed only when `workspace_id = app.current_workspace_id`.
- **`workspaces`**:
  - `SELECT`: Requires `app.current_user_id` AND (`owner_id = current_user_id` OR active membership in `workspace_memberships`); if `app.current_workspace_id` is set, restricts strictly to `id = app.current_workspace_id`.
  - `INSERT`: Requires `owner_id = app.current_user_id`.
  - `UPDATE`: Requires `id = app.current_workspace_id`.
  - `DELETE`: Requires `id = app.current_workspace_id` AND `owner_id = app.current_user_id`.
- **`audit_logs`**:
  - `SELECT`: Scoped strictly to `workspace_id = app.current_workspace_id` (or `workspace_id IS NULL AND actor_user_id = app.current_user_id` for user-level auth events).
  - `INSERT`: Allowed for backend event recording; `UPDATE` and `DELETE` are denied by both RLS and revoked PostgreSQL privileges.

## Intentionally Global Tables

- **`users`**: Global user accounts allow a single registered identity to collaborate across multiple workspaces with independent roles.
- **`user_sessions`**: Global per-user sessions allow workspace switching without re-authenticating while guaranteeing single-action revocation on logout or password change.
- **Redis rate-limit keys**: Scoped strictly by `finpilot:ratelimit:auth:{scope}:{client_ip}`. No tenant/workspace data or identity credentials are cached in Redis in Phase 2.
