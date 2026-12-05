"""Phase 3 cross-tenant isolation, composite FK, and PostgreSQL RLS tests."""

from collections.abc import Callable
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.db.session import set_db_tenant_context
from tests.conftest import register_and_get_headers

_WORKSPACE_TABLES: tuple[str, ...] = (
    "evidence_records",
    "companies",
    "securities",
    "financial_statements",
    "financial_metrics",
    "market_data",
    "economic_indicators",
    "portfolios",
    "portfolio_holdings",
    "ingestion_records",
)


async def test_phase3_cross_tenant_isolation_and_composite_fk_guards(
    live_settings: Settings,
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Prevent cross-workspace reads, cross-workspace FK references, and RLS bypass."""
    async with make_live_client() as client_a, make_live_client() as client_b:
        _, csrf_a = await register_and_get_headers(
            client_a, live_app, full_name="Tenant A User", email_prefix="p3-iso-a"
        )
        _, csrf_b = await register_and_get_headers(
            client_b, live_app, full_name="Tenant B User", email_prefix="p3-iso-b"
        )

        ws_a = str(
            (
                await client_a.post(
                    "/api/v1/workspaces", json={"name": "Iso Desk A"}, headers=csrf_a
                )
            ).json()["id"]
        )
        ws_b = str(
            (
                await client_b.post(
                    "/api/v1/workspaces", json={"name": "Iso Desk B"}, headers=csrf_b
                )
            ).json()["id"]
        )
        headers_a = {**csrf_a, "X-Workspace-ID": ws_a}
        headers_b = {**csrf_b, "X-Workspace-ID": ws_b}

        src_code = f"ISO_SRC_{uuid4().hex[:6].upper()}"
        live_app.state._test_created_source_codes.append(src_code)  # type: ignore[attr-defined]
        src_id = str(
            (
                await client_a.post(
                    "/api/v1/sources",
                    json={
                        "name": "Global ISO Source",
                        "provider_code": src_code,
                        "description": "Shared source registry entry",
                        "source_type": "official_regulator",
                        "trust_tier": "tier_1",
                    },
                    headers=headers_a,
                )
            ).json()["id"]
        )

        # Workspace B creates Company B, Security B, Evidence B, Portfolio B.
        comp_b = str(
            (
                await client_b.post(
                    "/api/v1/companies",
                    json={
                        "name": "Secret Corp B",
                        "sector": "HEALTH_CARE",
                        "industry": "PHARMACEUTICALS",
                        "country": "US",
                        "exchange": "NYSE",
                        "currency": "USD",
                    },
                    headers=headers_b,
                )
            ).json()["id"]
        )
        sec_b = str(
            (
                await client_b.post(
                    "/api/v1/securities",
                    json={
                        "company_id": comp_b,
                        "ticker": "SECB",
                        "exchange": "NYSE",
                        "currency": "USD",
                        "security_type": "equity",
                    },
                    headers=headers_b,
                )
            ).json()["id"]
        )
        ev_b = str(
            (
                await client_b.post(
                    "/api/v1/evidence",
                    json={
                        "source_id": src_id,
                        "evidence_type": "regulatory_filing",
                        "entity_type": "company",
                        "retrieval_timestamp": "2026-02-01T12:00:00Z",
                    },
                    headers=headers_b,
                )
            ).json()["id"]
        )
        port_b = str(
            (
                await client_b.post(
                    "/api/v1/portfolios",
                    json={"name": "Portfolio B", "base_currency": "USD"},
                    headers=headers_b,
                )
            ).json()["id"]
        )

        # Workspace A creates Company A and Portfolio A.
        comp_a = str(
            (
                await client_a.post(
                    "/api/v1/companies",
                    json={
                        "name": "Desk A Corp",
                        "sector": "INFORMATION_TECHNOLOGY",
                        "industry": "SOFTWARE",
                        "country": "US",
                        "exchange": "NASDAQ",
                        "currency": "USD",
                    },
                    headers=headers_a,
                )
            ).json()["id"]
        )
        port_a = str(
            (
                await client_a.post(
                    "/api/v1/portfolios",
                    json={"name": "Portfolio A", "base_currency": "USD"},
                    headers=headers_a,
                )
            ).json()["id"]
        )

        # 1. API Isolation: User A cannot read Workspace B resources or pass ws_b header.
        assert (
            await client_a.get(f"/api/v1/companies/{comp_b}", headers=headers_a)
        ).status_code == 404
        assert (
            await client_a.get(f"/api/v1/securities/{sec_b}", headers=headers_a)
        ).status_code == 404
        assert (
            await client_a.get(f"/api/v1/evidence/{ev_b}", headers=headers_a)
        ).status_code == 404
        assert (
            await client_a.get(f"/api/v1/portfolios/{port_b}", headers=headers_a)
        ).status_code == 404
        assert (await client_a.get("/api/v1/companies", headers=headers_b)).status_code == 403

        # 2. Cross-tenant relationships rejected by API:
        #    Portfolio A cannot hold Security B; Statement A cannot reference Evidence B.
        cross_holding = await client_a.post(
            f"/api/v1/portfolios/{port_a}/holdings",
            json={"security_id": sec_b, "quantity": "10.00000000", "currency": "USD"},
            headers=headers_a,
        )
        assert cross_holding.status_code == 404

        cross_stmt = await client_a.post(
            "/api/v1/financial-statements",
            json={
                "company_id": comp_a,
                "statement_type": "income_statement",
                "reporting_period_type": "annual",
                "fiscal_year": 2025,
                "period_start": "2025-01-01",
                "period_end": "2025-12-31",
                "publication_date": "2026-02-01",
                "currency": "USD",
                "source_id": src_id,
                "evidence_id": ev_b,
            },
            headers=headers_a,
        )
        assert cross_stmt.status_code == 404

    # 3. Direct Database Composite FK & RLS Verification with pool_size=1 non-superuser role.
    runtime_engine = create_async_engine(
        live_settings.runtime_database_url,
        pool_size=1,
        max_overflow=0,
    )
    runtime_factory = async_sessionmaker(bind=runtime_engine, class_=AsyncSession)
    ws_a_uuid = UUID(ws_a)
    ws_b_uuid = UUID(ws_b)

    try:
        # Without tenant context, ALL 10 Phase 3 workspace tables return 0 rows.
        async with runtime_factory() as db:
            for table in _WORKSPACE_TABLES:
                rows = (await db.execute(text(f"SELECT id FROM {table}"))).all()  # noqa: S608
                assert rows == [], f"RLS leaked rows from {table} without context"

        # Scoped to Workspace A: cannot see Workspace B records, and composite FK blocks
        # inserting a holding in Workspace A referencing Security B or Portfolio B.
        async with runtime_factory() as db:
            await set_db_tenant_context(db, user_id=None, workspace_id=ws_a_uuid)
            visible_companies = (await db.execute(text("SELECT id FROM companies"))).all()
            assert {row[0] for row in visible_companies} == {UUID(comp_a)}

            with pytest.raises(IntegrityError):
                await db.execute(
                    text(
                        "INSERT INTO portfolio_holdings "
                        "(id, workspace_id, portfolio_id, security_id, quantity, currency) "
                        "VALUES (:id, :wid, :pid, :sid, 5.0, 'USD')"
                    ),
                    {
                        "id": uuid4(),
                        "wid": ws_a_uuid,
                        "pid": UUID(port_a),
                        "sid": UUID(sec_b),
                    },
                )
            await db.rollback()

            await set_db_tenant_context(db, user_id=None, workspace_id=ws_a_uuid)
            with pytest.raises(IntegrityError):
                await db.execute(
                    text(
                        "INSERT INTO financial_statements "
                        "(id, workspace_id, company_id, statement_type, reporting_period_type, "
                        "fiscal_year, period_start, period_end, publication_date, currency, "
                        "source_id, evidence_id) "
                        "VALUES (:id, :wid, :cid, 'income_statement', 'annual', 2025, "
                        "'2025-01-01', '2025-12-31', '2026-02-01', 'USD', :src, :ev)"
                    ),
                    {
                        "id": uuid4(),
                        "wid": ws_a_uuid,
                        "cid": UUID(comp_a),
                        "src": UUID(src_id),
                        "ev": UUID(ev_b),
                    },
                )
            await db.rollback()

        # Pooled connection reuse check: Workspace A context must NOT leak into next session.
        async with runtime_factory() as db:
            ws_ctx = await db.scalar(
                text("SELECT NULLIF(current_setting('app.current_workspace_id', true), '')")
            )
            assert ws_ctx is None
            b_rows = (
                await db.execute(
                    text("SELECT id FROM companies WHERE workspace_id = :wid"),
                    {"wid": ws_b_uuid},
                )
            ).all()
            assert b_rows == []
    finally:
        await runtime_engine.dispose()
