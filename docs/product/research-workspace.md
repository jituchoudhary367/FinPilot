# Research Workspace Overview & Management

FinPilot provides a multi-tenant, RBAC-enforced Research Workspace for organizing financial research workflows, tracking execution health, and managing historical analyses.

## Primary Views

- **Overview (`/overview`)**: Displays workspace-scoped KPI counts (`Total Research Runs`, `Completed Runs`, `In Progress`, `Failed / Attention Needed`), recent research runs with workflow and QA status badges, recent generated reports, and registered workspace portfolios.
- **Research Workflows (`/research`)**: Filterable table supporting search across titles and queries, category filtering (`company_research`, `financial_performance`, `risk_analysis`, `portfolio_analysis`, `macroeconomic_research`, `comprehensive_investment_research`), workflow state filtering, QA status filtering (`passed`, `passed_with_warnings`, `failed`), and an `include_archived` toggle.

## Workspace Operations

- **Rename & Archive (`PATCH /api/v1/research/{run_id}`)**: Authorized analysts (`member`, `admin`, `owner`) can rename runs or soft-archive superseded workflows without deleting underlying execution traces, QA reports, or report versions.
- **RBAC Enforcement**: `viewer` members have read-only access (`research:read`, `report:read`) and cannot initiate, rename, archive, generate, export, or share workflows or reports.
- **Tenant Isolation**: Every query requires `X-Workspace-ID` validation and executes under PostgreSQL Row-Level Security (`app.current_workspace_id`).
