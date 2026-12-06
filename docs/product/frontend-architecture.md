# Frontend Architecture

The FinPilot web client is built with **Next.js 15 (App Router)**, **React 19**, **TypeScript (`strict: true`)**, and **Tailwind CSS**, integrating cleanly over cookie/CSRF-authenticated REST endpoints.

## Layer Organization (`frontend/src/`)

- `lib/api-client.ts`: Centralized `apiRequest<T>` and `apiDownloadBlob` wrappers handling `credentials: "include"`, automatic CSRF injection (`X-CSRF-Token`), transparent access-token refresh retries, workspace context headers (`X-Workspace-ID`), timeouts, and typed `ApiClientError` normalization.
- `types/`: Explicit TypeScript contracts (`auth.ts`, `workspace.ts`, `common.ts`, `research.ts`, `reports.ts`, `quality.ts`, `data.ts`) aligned 1:1 with backend Pydantic schemas.
- `services/`: Typed endpoint adapters (`auth.ts`, `workspaces.ts`, `research.ts`, `reports.ts`, `quality.ts`, `data.ts`).
- `components/`:
  - `layout/app-shell.tsx`: Authenticated navigation shell across `Overview`, `Research`, `Reports`, `Portfolios`, `Data Sources`, `QA & Evaluation`, and `Settings`, plus workspace switcher and sign-out controls.
  - `charts/financial-charts.tsx`: Accessible inline SVG charts (`SparklineChartCard`, `HorizontalBarBreakdown`) paired with tabular data breakdowns displaying units and reporting periods.
  - `common/status-badges.tsx` & `feedback-modal.tsx`: Shared workflow/QA status pills and feedback capture form.
- `app/`: App Router pages (`/overview`, `/research`, `/research/new`, `/research/[runId]`, `/reports`, `/reports/[reportId]`, `/portfolios`, `/data-sources`, `/evidence/[evidenceId]`, `/qa`, `/workspaces/*`).
- `__tests__/`: Vitest + React Testing Library integration tests validating dashboard state, 4-step wizard validation, bounded polling termination, interactive report sections, Finding/Evidence inspection, FAILED QA export gates, sharing, and feedback submission.
