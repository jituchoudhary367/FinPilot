# FinPilot Phase 3 — Data Layer Architecture

## Overview

Phase 3 establishes FinPilot's workspace-scoped financial persistence layer, global reference vocabularies, global source registry, provenance evidence registry, and ingestion execution metadata without introducing ingestion workers, financial ratio calculations, or agent workflows.

## Layered Persistence Architecture

```text
FastAPI Endpoints (backend/app/api/v1/endpoints/)
  ├─ Authentication, CSRF, X-Workspace-ID resolution, RBAC permission checks
  └─ Request/Response Pydantic schemas (strict Decimals, UTC normalization, enums)
       │
       ▼
Domain Services (backend/app/services/)
  ├─ Cross-entity ownership validation (same-workspace checks)
  ├─ Reference code validation & source/evidence verification
  └─ IntegrityError -> structured HTTP 409 conflict translation
       │
       ▼
Repositories (backend/app/repositories/)
  ├─ Workspace-scoped SQLAlchemy 2.x async queries
  ├─ Filtering and PaginatedResponse counts (paginate_scalars)
  └─ CRUD persistence
       │
       ▼
PostgreSQL 16 (Non-superuser NOBYPASSRLS role + FORCE RLS + Composite FKs)
```

## Workspace Ownership vs Global Reference Boundaries

| Category | Tables | Rationale |
|---|---|---|
| **Global Reference Tables** | `ref_currencies`, `ref_countries`, `ref_exchanges`, `ref_sectors`, `ref_industries` | Canonical standardized lookup codes (read-only `SELECT` for `finpilot_app`). |
| **Global Provider Catalog** | `sources` | Shared definitions of external data providers (`SEC EDGAR`, `FRED`, etc.), distinct from future workspace-scoped credentials. |
| **Workspace-Owned Research Data** | `companies`, `securities`, `financial_statements`, `financial_metrics`, `market_data`, `economic_indicators`, `portfolios`, `portfolio_holdings`, `evidence_records`, `ingestion_records` | Tenant-isolated via `workspace_id`, composite foreign keys, and `FORCE ROW LEVEL SECURITY`. |

## Financial Value Precision Rules

- Never store monetary amounts, prices, quantities, or ratios in floating-point columns (`FLOAT`/`DOUBLE`).
- Prices (`open_price`, `high_price`, `low_price`, `close_price`, `adjusted_close`, `average_purchase_price`): `NUMERIC(20, 6)`.
- Quantities (`portfolio_holdings.quantity`): `NUMERIC(24, 8)`.
- Financial metrics & economic values (`financial_metrics.value`, `original_value`, `economic_indicators.value`): `NUMERIC(24, 6)`.
- Market volumes (`market_data.volume`): `NUMERIC(24, 4)`.
- Missing values remain SQL `NULL`; never silently coerce missing numbers to `0`.
- `financial_metrics.original_value` preserves pre-normalization values when unit normalization is performed.

## API Contracts

Workspace-scoped Phase 3 endpoints resolve tenant context from `X-Workspace-ID` alongside `HttpOnly` cookie/Bearer authentication and `X-CSRF-Token` (on mutations):

- **Companies & Securities**: `POST/GET /api/v1/companies`, `GET/PATCH/DELETE /api/v1/companies/{company_id}`, `POST/GET /api/v1/securities`, `GET /api/v1/securities/{security_id}`
- **Financial Data**: `POST/GET /api/v1/financial-statements`, `GET /api/v1/financial-statements/{statement_id}`, `POST/GET /api/v1/financial-metrics`
- **Market & Economic**: `POST/GET /api/v1/market-data`, `POST/GET /api/v1/economic-indicators`
- **Portfolios**: `POST/GET /api/v1/portfolios`, `GET /api/v1/portfolios/{portfolio_id}`, `POST/GET /api/v1/portfolios/{portfolio_id}/holdings`
- **Sources, Evidence & Ingestions**: `POST/GET /api/v1/sources`, `GET/PATCH /api/v1/sources/{source_id}`, `POST/GET /api/v1/evidence`, `GET /api/v1/evidence/{evidence_id}`, `POST /api/v1/evidence/{evidence_id}/validate`, `POST/GET /api/v1/ingestions`, `GET /api/v1/ingestions/{ingestion_id}`

## Known Limitations

- No live external connectors (SEC, FRED, Alpha Vantage), Celery workers, or MCP tools are active in Phase 3; `ingestion_records` stores execution metadata only.
- Ratios, portfolio returns, and derived analytics are deferred to subsequent phases.
