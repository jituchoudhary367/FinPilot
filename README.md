# FinPilot

FinPilot is a multi-agent financial research and decision-support platform.

---

## Architecture Overview

```text
FinPilot/
├── frontend/                 # Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS, shadcn/ui
├── backend/                  # FastAPI, Pydantic Settings, SQLAlchemy 2.x (async), Alembic, Redis
├── infrastructure/docker/    # Container build definitions for backend and frontend
├── docs/
│   ├── architecture/         # Identity, data layer, MCP gateway, DB schema, source & provenance docs
│   ├── integrations/         # Financial provider adapter design & compatibility matrix
│   └── security/             # Authentication, RBAC, tenant isolation / RLS, MCP security docs
├── .github/workflows/        # Automated CI quality checks (lint, format, typecheck, tests, build)
├── .env.example              # Environment variable template (no real credentials)
└── docker-compose.yml        # Local stack: PostgreSQL, Redis, FastAPI backend, Next.js frontend
```

### Key Documentation

- [Identity & Access Control Architecture](docs/architecture/identity-and-access-control.md)
- [Data Layer Architecture](docs/architecture/data-layer.md)
- [Database Schema & ERD](docs/architecture/database-schema.md)
- [Source Registry & Trust Tiers](docs/architecture/source-registry.md)
- [Evidence & Provenance Registry](docs/architecture/evidence-provenance.md)
- [Authentication & Session Security](docs/security/authentication.md)
- [Role-Based Access Control (RBAC)](docs/security/rbac.md)
- [Tenant Isolation & PostgreSQL RLS](docs/security/tenant-isolation.md)
- [Data Layer Tenant Isolation](docs/security/data-tenant-isolation.md)
- [MCP Gateway Architecture](docs/architecture/mcp-gateway.md)
- [MCP Server Registry & Lifecycle](docs/architecture/mcp-server-registry.md)
- [MCP Tool Governance & Permissions](docs/architecture/tool-permissions.md)
- [MCP Gateway Security Controls](docs/security/mcp-security.md)
- [Provider Integrations](docs/integrations/provider-integrations.md)
- [Provider Compatibility Matrix](docs/integrations/provider-compatibility.md)
- [Financial Data Processing Architecture](docs/architecture/financial-data-processing.md)
- [Extraction & Normalization](docs/architecture/extraction-and-normalization.md)
- [Data Quality Validation](docs/architecture/data-validation.md)
- [Financial Reconciliation Policy](docs/architecture/financial-reconciliation.md)
- [Deterministic Calculation Engine](docs/architecture/calculation-engine.md)
- [Evidence Provenance & Lineage](docs/architecture/data-lineage.md)
- [Agent Runtime Architecture](docs/architecture/agent-runtime.md)
- [Multi-Agent Orchestrator Architecture](docs/architecture/orchestrator.md)
- [Workflow Planning & Routing](docs/architecture/workflow-planning.md)
- [Workflow & Agent State Machines](docs/architecture/workflow-state-machine.md)
- [Agent Contracts & Context](docs/architecture/agent-contracts.md)
- [Execution Reliability & Recovery](docs/architecture/execution-reliability.md)
- [Agent Execution Security](docs/security/agent-execution-security.md)
- [Shared Agent Contracts](docs/agents/shared-agent-contracts.md)
- [Evidence & Standardized Findings](docs/agents/evidence-and-findings.md)
- [Market Research Agent](docs/agents/market-research-agent.md)
- [Financial Statement Agent](docs/agents/financial-statement-agent.md)
- [Risk Analysis Agent](docs/agents/risk-analysis-agent.md)
- [Portfolio Analysis Agent](docs/agents/portfolio-analysis-agent.md)
- [Economic Research Agent](docs/agents/economic-research-agent.md)
- [Investment Committee Agent](docs/agents/investment-committee-agent.md)
- [Guardrails Architecture](docs/quality/guardrails-architecture.md)
- [Financial Research Safety Policies](docs/quality/financial-research-policies.md)
- [Evidence & Claim Verification](docs/quality/evidence-verification.md)
- [Automated Evaluation Harness](docs/quality/evaluation-harness.md)
- [Evaluation Datasets](docs/quality/evaluation-datasets.md)
- [Agent Evaluation Metrics](docs/quality/agent-evaluation-metrics.md)
- [Research Quality Assurance](docs/quality/research-qa.md)
- [Quality Gates & Thresholds](docs/quality/quality-gates.md)
- [Regression Tracking & Feedback](docs/quality/regression-testing.md)
- [Adversarial & Red-Team Testing](docs/quality/adversarial-testing.md)
- [Research Workspace Overview & Management](docs/product/research-workspace.md)
- [Research Creation Flow](docs/product/research-creation.md)
- [Workflow Tracking & Real-Time Polling](docs/product/workflow-tracking.md)
- [Structured Report Generation & Versioning](docs/product/report-generation.md)
- [Interactive Research Report Viewer](docs/product/report-viewer.md)
- [Finding & Evidence Exploration](docs/product/evidence-exploration.md)
- [Report Export Architecture & Security](docs/product/report-export.md)
- [Workspace-Scoped Report Sharing](docs/product/report-sharing.md)
- [Analyst Feedback & Research Iteration](docs/product/feedback-and-iteration.md)
- [Frontend Architecture](docs/product/frontend-architecture.md)
- [End-to-End User Guide](docs/product/user-guide.md)

### Implemented API Endpoints

- **Health & Readiness**: `GET /health`, `GET /ready`, `GET /api/v1/health`
- **Authentication**: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`, `POST /api/v1/auth/change-password`
- **Workspaces & Memberships**: `POST/GET /api/v1/workspaces`, `GET/PATCH/DELETE /api/v1/workspaces/{workspace_id}`, `GET/POST/PATCH/DELETE /api/v1/workspaces/{workspace_id}/members...`, `POST /api/v1/workspaces/{workspace_id}/transfer-ownership`
- **Workspace-Scoped Data Layer (`X-Workspace-ID` header)**:
  - Companies & Securities: `POST/GET /api/v1/companies`, `GET/PATCH/DELETE /api/v1/companies/{id}`, `POST/GET /api/v1/securities`, `GET /api/v1/securities/{id}`
  - Financial Data: `POST/GET /api/v1/financial-statements`, `GET /api/v1/financial-statements/{id}`, `POST/GET /api/v1/financial-metrics`
  - Market & Economic: `POST/GET /api/v1/market-data`, `POST/GET /api/v1/economic-indicators`
  - Portfolios: `POST/GET /api/v1/portfolios`, `GET /api/v1/portfolios/{id}`, `POST/GET /api/v1/portfolios/{id}/holdings`
  - Sources, Evidence & Ingestions: `POST/GET /api/v1/sources`, `GET/PATCH /api/v1/sources/{id}`, `POST/GET /api/v1/evidence`, `GET /api/v1/evidence/{id}`, `POST /api/v1/evidence/{id}/validate`, `POST/GET /api/v1/ingestions`, `GET /api/v1/ingestions/{id}`
  - Centralized MCP Gateway: `POST/GET /api/v1/mcp/servers`, `GET/PATCH /api/v1/mcp/servers/{id}`, `POST /api/v1/mcp/servers/{id}/{connect,disconnect,discover}`, `GET /api/v1/mcp/servers/{id}/health`, `GET /api/v1/mcp/tools`, `POST /api/v1/mcp/tools/{id}/{approve,disable}`, `GET/POST/PATCH/DELETE /api/v1/mcp/permissions`, `GET/POST /api/v1/mcp/credentials`, `POST /api/v1/mcp/credentials/{id}/{rotate,revoke}`, `POST /api/v1/mcp/execute`, `GET /api/v1/mcp/executions`, `GET /api/v1/mcp/telemetry`
  - Financial Data Processing Engine: `POST/GET /api/v1/data-processing/runs`, `GET /api/v1/data-processing/runs/{run_id}`, `GET /api/v1/data-processing/runs/{run_id}/stages`, `GET /api/v1/raw-data`, `GET /api/v1/raw-data/{raw_record_id}`, `GET /api/v1/validation/results`, `GET /api/v1/validation/results/{validation_id}`, `GET /api/v1/reconciliation/conflicts`, `GET /api/v1/reconciliation/{reconciliation_id}`, `POST/GET /api/v1/calculations`, `GET /api/v1/calculations/{calculation_id}`, `GET /api/v1/provenance/{entity_type}/{entity_id}`
  - Agent Runtime & Research Orchestrator: `POST/GET /api/v1/research`, `GET/PATCH /api/v1/research/{run_id}`, `GET /api/v1/research/{run_id}/status`, `POST /api/v1/research/{run_id}/{cancel,retry,rerun}`, `GET /api/v1/research/{run_id}/graph`, `GET /api/v1/research/{run_id}/events`, `GET/POST /api/v1/agents`, `GET /api/v1/executions`, `GET /api/v1/executions/{execution_id}`, `GET /api/v1/executions/{execution_id}/llm`
  - Guardrails, Evaluations & Research QA: `GET /api/v1/guardrails/policies`, `GET /api/v1/guardrails/violations`, `GET/POST /api/v1/research/{research_id}/qa{/run}`, `GET /api/v1/research/{research_id}/claims`, `GET /api/v1/research/{research_id}/verification`, `GET/POST /api/v1/evaluations/runs`, `GET /api/v1/evaluations/runs/{run_id}`, `GET /api/v1/evaluations/datasets`, `GET /api/v1/evaluations/agents/{agent_id}`, `GET/POST /api/v1/evaluations/regressions{/compare}`, `GET /api/v1/quality/metrics`, `GET/POST /api/v1/quality/feedback`, `POST /api/v1/feedback`, `GET /api/v1/research/{research_id}/feedback`
  - Research Reports, Export & Sharing: `POST /api/v1/reports/generate`, `GET /api/v1/reports`, `GET /api/v1/reports/{report_id}`, `GET /api/v1/reports/{report_id}/versions`, `POST/GET /api/v1/reports/{report_id}/export{,s}`, `POST/GET /api/v1/reports/{report_id}/share{,s}`, `DELETE /api/v1/reports/{report_id}/share/{share_id}`, `GET /api/v1/reports/{report_id}/findings`, `GET /api/v1/reports/{report_id}/qa`, `GET /api/v1/findings/{finding_id}`, `GET /api/v1/findings/{finding_id}/evidence`

---

## Prerequisites

For containerized startup:
- Docker Engine / Docker Desktop with Docker Compose v2

For local development without containers (or connecting to containerized Postgres/Redis):
- Python `3.12+` and [`uv`](https://docs.astral.sh/uv/)
- Node.js `22+` and `npm`

---

## Environment Setup

Create your local `.env` file from the template:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Update placeholder credentials (`POSTGRES_PASSWORD`, `APP_DB_PASSWORD`, `JWT_SECRET_KEY`, `TOKEN_HASH_SECRET`, `MCP_CREDENTIAL_ENCRYPTION_KEY`) before starting services. Never commit `.env` to source control.

---

## Docker Startup (Recommended)

Start PostgreSQL, Redis, FastAPI backend, and Next.js frontend together:

```bash
docker compose up --build -d
```

Apply database migrations (creates tables, RLS policies, and the non-superuser `APP_DB_USER` role):

```bash
docker compose exec backend alembic upgrade head
```

Check container health:

```bash
docker compose ps
```

Access services:
- Frontend: `http://localhost:3000` (Overview: `/overview`; Research: `/research`, `/research/new`, `/research/[runId]`; Reports: `/reports`, `/reports/[reportId]`; Portfolios: `/portfolios`; Data Sources & Evidence: `/data-sources`, `/evidence/[evidenceId]`; QA & Evaluation: `/qa`; Auth & Settings: `/login`, `/register`, `/workspaces`)
- Backend OpenAPI docs (non-production): `http://localhost:8000/docs`
- Process health: `http://localhost:8000/health`
- Dependency readiness: `http://localhost:8000/ready`

Stop services (preserving PostgreSQL and Redis volumes):

```bash
docker compose down
```

---

## Local Development Instructions

### 1. Start Infrastructure Dependencies

If you do not have PostgreSQL and Redis installed locally, run only the data services via Docker Compose:

```bash
docker compose up -d postgres redis
```

### 2. Backend (FastAPI)

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

---

## Database Migration Commands

Run all Alembic commands from `backend/`:

```bash
cd backend

# Apply all pending migrations
uv run alembic upgrade head

# Check current migration revision
uv run alembic current

# Create a new autogenerated migration
uv run alembic revision --autogenerate -m "describe_change"

# Roll back one migration
uv run alembic downgrade -1
```

---

## Testing & Quality Commands

### Backend

Integration, RBAC, composite FK, and PostgreSQL RLS tests run against an isolated `finpilot_test` database (never against development data):

```bash
# One-time setup for isolated test database
docker compose exec postgres psql -U finpilot -d postgres -c "CREATE DATABASE finpilot_test;"
cd backend
POSTGRES_DB=finpilot_test uv run alembic upgrade head

# Quality & full test suite
uv run ruff check .
uv run ruff format --check .
uv run python -c "from app.main import app, create_app; assert app is not None; assert create_app() is not None"
uv run pytest -v
```

### Frontend

```bash
cd frontend
npm run lint
npm run format:check
npm run typecheck
npm run build
```

---

## Troubleshooting

- **Backend `/ready` returns `503 Service Unavailable`**:
  Verify PostgreSQL and Redis are running and reachable with the credentials in `.env`, and confirm `alembic upgrade head` has been applied so the `APP_DB_USER` role exists. Check `docker compose logs postgres redis backend`.
- **Host port already allocated (e.g., `5432` or `6379`)**:
  Another local service or container is using the default host port. Update `POSTGRES_PORT` or `REDIS_PORT` in `.env` (for example `REDIS_PORT=6380`) and re-run `docker compose up -d`.
- **CORS errors or missing cookies in the browser**:
  Ensure `CORS_ORIGINS` in `.env` includes the exact frontend origin (e.g., `["http://localhost:3000"]`), `NEXT_PUBLIC_API_BASE_URL` matches the backend URL on the same host (`localhost` vs `127.0.0.1`), and `COOKIE_SECURE=false` for local HTTP development.
- **Frontend fails startup with environment validation error**:
  Confirm `NEXT_PUBLIC_API_BASE_URL` is a valid URL and `NEXT_PUBLIC_API_V1_PREFIX` starts with `/`.
- **Alembic fails to connect to PostgreSQL**:
  When running Alembic from your host machine, ensure `POSTGRES_HOST=localhost` in `.env`. Inside Docker Compose, the backend service overrides `POSTGRES_HOST=postgres`.
