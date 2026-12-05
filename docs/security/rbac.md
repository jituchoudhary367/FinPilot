# Role-Based Access Control (RBAC)

## Workspace Roles & Permission Matrix

Permissions are defined explicitly via `Permission` (`backend/app/core/permissions.py`) and mapped via `ROLE_PERMISSIONS`:

| Permission | Owner | Admin | Member | Viewer |
|---|:---:|:---:|:---:|:---:|
| `workspace:read` | Yes | Yes | Yes | Yes |
| `workspace:update` | Yes | Yes | No | No |
| `workspace:delete` | Yes | No | No | No |
| `workspace:transfer_ownership` | Yes | No | No | No |
| `member:read` | Yes | Yes | Yes | Yes |
| `member:manage` | Yes | Yes | No | No |
| `resource:read` *(future)* | Yes | Yes | Yes | Yes |
| `resource:write` *(future)* | Yes | Yes | Yes | No |

## Guardrails & Business Invariants

1. **Deny-by-Default**: Protected endpoints must declare `require_workspace_permission(...)` (or `get_workspace_context` for voluntary self-removal). Unauthenticated requests receive `401`; missing membership or missing permission receives `403`.
2. **No Self-Elevation**: Users cannot modify their own workspace role (`PATCH /workspaces/{id}/members/{self}` is rejected with `403`).
3. **Owner Role Protection**:
   - The `owner` role cannot be assigned via `POST /members` or `PATCH /members/{user_id}`.
   - Admins cannot modify or remove an `owner`.
   - The final active `owner` of a workspace cannot be removed or leave (`409 final_owner_protected`).
4. **Explicit Ownership Transfer**: Only the current `owner` may invoke `POST /workspaces/{id}/transfer-ownership` to promote another active member to `owner` (demoting the previous owner to `admin` and recording a `workspace.ownership_transferred` audit event).
5. **Frontend Is Advisory Only**: UI controls hide/disable actions based on `workspace.permissions`, while all authorization enforcement occurs strictly in the FastAPI backend.
