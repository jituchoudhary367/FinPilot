# Identity & Access Control Architecture

## Overview

FinPilot Phase 2 establishes a defense-in-depth identity, workspace, authorization, and audit architecture. Every protected request traverses the following pipeline before touching workspace data:

```text
User
  |
  v
Authentication (JWT in HttpOnly Cookie or Bearer Header)
  |
  v
Session Validation (PostgreSQL user_sessions + user.status == 'active')
  |
  v
CSRF Validation (Double-submit X-CSRF-Token on cookie-authenticated mutations)
  |
  v
Workspace Context Resolution (SET LOCAL app.current_user_id + app.current_workspace_id)
  |
  v
Membership Validation (active WorkspaceMembership + active Workspace)
  |
  v
Role-Based Authorization (Permission check via ROLE_PERMISSIONS)
  |
  v
Resource Access (Application query scoping + PostgreSQL RLS)
  |
  v
Audit Logging (Append-only audit_logs + structured JSON logs)
```

## Centralized Enforcement

All security checks live in centralized backend dependencies (`backend/app/api/deps.py`) rather than route-level conditionals:

1. `get_auth_context`: Validates the signed JWT, verifies the backing `UserSession` row has not been revoked or expired, confirms `User.status == "active"`, and binds `app.current_user_id` inside the transaction.
2. `require_csrf`: Verifies the `X-CSRF-Token` header matches the `finpilot_csrf_token` cookie in constant time for cookie-authenticated `POST`, `PUT`, `PATCH`, and `DELETE` requests.
3. `get_workspace_context`: Binds `app.current_workspace_id` via `SET LOCAL`, resolves the active `Workspace` and active `WorkspaceMembership`, and fails closed with `403` (`workspace_access_denied`) for both unauthorized and non-existent workspace IDs to prevent enumeration.
4. `require_workspace_permission(permission)`: Enforces explicit permission checks using `ROLE_PERMISSIONS` and persists an `authz.permission_denied` audit record on denial.

## Audit Event Structure

Security-relevant actions are recorded in `audit_logs` (PostgreSQL) and emitted as structured JSON logs via `backend/app/services/audit.py`:

| Field | Purpose |
|---|---|
| `id` | Unique UUID event identifier |
| `actor_user_id` | Authenticated or attempted user UUID (`NULL` if unknown) |
| `workspace_id` | Workspace UUID when applicable (`NULL` for global auth or denied non-member probes) |
| `action` | Namespaced event action (e.g., `auth.login.failed`, `workspace.created`, `membership.role_changed`, `workspace.ownership_transferred`, `authz.permission_denied`) |
| `resource_type`, `resource_id` | Target entity metadata |
| `outcome` | `success`, `failure`, or `denied` |
| `request_id` | Correlation ID from `X-Request-ID` middleware |
| `metadata_json` | Redacted safe JSONB metadata (passwords, tokens, secrets, and cookies are stripped) |
| `created_at` | UTC timestamp |

Failed logins and authorization denials are persisted in an independent committed transaction (`record_standalone_audit_event`) so audit records survive request rollbacks. The runtime database role (`finpilot_app`) holds `SELECT` and `INSERT` privileges only on `audit_logs`—`UPDATE` and `DELETE` are revoked at both the PostgreSQL privilege and RLS policy layers.

## Extensibility for Future Phases

Future modules (research projects, research runs, agent executions, MCP configurations, portfolios, reports, evaluations, human reviews) should:
- Include a non-nullable `workspace_id` foreign key referencing `workspaces.id`.
- Enable and force PostgreSQL RLS keyed on `app.current_workspace_id`.
- Depend on `require_workspace_permission(Permission.RESOURCE_READ)` or `require_workspace_permission(Permission.RESOURCE_WRITE)` (plus future resource-specific permissions added to `Permission`).
