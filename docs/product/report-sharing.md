# Workspace-Scoped Report Sharing

FinPilot supports secure collaborative sharing strictly within workspace tenant boundaries via `POST /api/v1/reports/{report_id}/share`, `GET /api/v1/reports/{report_id}/shares`, and `DELETE /api/v1/reports/{report_id}/share/{share_id}`.

## Security Guarantees

- **No Public or Anonymous Links**: FinPilot never generates anonymous tokens or unauthenticated external share URLs.
- **Strict Active Membership Validation**: Before creating a `ReportShareRecord`, `ReportsRepository.is_active_workspace_member` verifies that `shared_with_user_id` holds an active `WorkspaceMembership` (`status == "active"`) in the exact same `workspace_id`. Requests targeting external users are rejected (`403 target_user_not_workspace_member`).
- **Access Levels & Revocation**: Shares grant explicit `view` or `comment` access with optional reviewer notes and can be revoked at any time (`is_revoked=true`, `revoked_by_user_id`, `revoked_at`).
- **RBAC & Auditability**: Granting or revoking shares requires `Permission.REPORT_SHARE` (`member`, `admin`, `owner`) and writes immutable audit events (`report.shared`, `report.share_revoked`). All `report_shares` rows are protected by PostgreSQL Row-Level Security.
