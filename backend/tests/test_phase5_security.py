"""Phase 5 security tests: RBAC, tenant isolation, PostgreSQL RLS, raw immutability."""

from collections.abc import Callable
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.db.session import set_db_tenant_context
from app.models.calculation_record import CalculationRecord
from app.models.data_lineage_link import DataLineageLink
from app.models.data_processing_run import DataProcessingRun, DataProcessingStage
from app.models.raw_data_record import RawDataRecord
from app.models.reconciliation_record import ReconciliationRecord
from app.models.validation_result import ValidationResult
from tests.conftest import register_and_get_headers


async def test_phase5_rbac_cross_workspace_rls_and_raw_immutability(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    live_settings: Settings,
) -> None:
    """Enforce RBAC, gateway fail-safety, cross-tenant 404 + RLS, and raw immutability."""
    async with (
        make_live_client() as ac_a,
        make_live_client() as ac_viewer,
        make_live_client() as ac_b,
    ):
        _, csrf_a = await register_and_get_headers(
            ac_a, live_app, full_name="P5 Owner A", email_prefix="p5-sec-a"
        )
        viewer_data, csrf_v = await register_and_get_headers(
            ac_viewer, live_app, full_name="P5 Viewer A", email_prefix="p5-sec-v"
        )
        data_b, csrf_b = await register_and_get_headers(
            ac_b, live_app, full_name="P5 Owner B", email_prefix="p5-sec-b"
        )

        ws_a = str(
            (
                await ac_a.post("/api/v1/workspaces", json={"name": "P5 WS A"}, headers=csrf_a)
            ).json()["id"]
        )
        ws_b = str(
            (
                await ac_b.post("/api/v1/workspaces", json={"name": "P5 WS B"}, headers=csrf_b)
            ).json()["id"]
        )
        headers_a = {**csrf_a, "X-Workspace-ID": ws_a}
        headers_v = {**csrf_v, "X-Workspace-ID": ws_a}
        headers_b = {**csrf_b, "X-Workspace-ID": ws_b}

        assert (
            await ac_a.post(
                f"/api/v1/workspaces/{ws_a}/members",
                headers=headers_a,
                json={"email": viewer_data["user"]["email"], "role": "viewer"},
            )
        ).status_code == 201

        src_code = f"P5_SEC_{uuid4().hex[:6].upper()}"
        live_app.state._test_created_source_codes.append(src_code)  # type: ignore[attr-defined]
        src_id = str(
            (
                await ac_a.post(
                    "/api/v1/sources",
                    headers=headers_a,
                    json={
                        "name": "P5 Sec Source",
                        "provider_code": src_code,
                        "description": "Security test source",
                        "source_type": "official_regulator",
                        "trust_tier": "tier_1",
                        "is_official_provider": True,
                    },
                )
            ).json()["id"]
        )
        comp_id = str(
            (
                await ac_a.post(
                    "/api/v1/companies",
                    headers=headers_a,
                    json={
                        "name": "P5 Sec Co",
                        "sector": "INFORMATION_TECHNOLOGY",
                        "industry": "SOFTWARE",
                        "country": "US",
                        "exchange": "NASDAQ",
                        "currency": "USD",
                    },
                )
            ).json()["id"]
        )
        srv = (
            await ac_a.post(
                "/api/v1/mcp/servers",
                headers=headers_a,
                json={
                    "name": "p5-sec-mcp",
                    "provider_code": "SEC_EDGAR",
                    "description": "Security test MCP server",
                    "server_type": "internal_adapter",
                    "transport_type": "stdio",
                    "connection_config": {
                        "command": "python",
                        "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
                    },
                    "provider_category": "official_regulator",
                    "source_id": src_id,
                    "trust_tier": "tier_1",
                },
            )
        ).json()
        srv_id = srv["id"]
        disc = (await ac_a.post(f"/api/v1/mcp/servers/{srv_id}/discover", headers=headers_a)).json()
        sec_tool_id = next(
            t["id"] for t in disc["tools"] if t["tool_name"] == "get_sec_company_facts"
        )
        quote_tool_id = next(
            t["id"] for t in disc["tools"] if t["tool_name"] == "get_financial_quote"
        )

        # Viewer cannot trigger processing run or calculation (403)
        assert (
            await ac_viewer.post(
                "/api/v1/data-processing/runs",
                headers=headers_v,
                json={
                    "domain": "sec_financials",
                    "server_id": srv_id,
                    "tool_id": sec_tool_id,
                    "company_id": comp_id,
                },
            )
        ).status_code == 403
        assert (
            await ac_viewer.post(
                "/api/v1/calculations",
                headers=headers_v,
                json={"metric_name": "current_ratio", "observation_ids": [str(uuid4())]},
            )
        ).status_code == 403

        # Unauthorized / unapproved MCP tool fails safely and records failed run visibly
        unauth_run = await ac_a.post(
            "/api/v1/data-processing/runs",
            headers=headers_a,
            json={
                "domain": "sec_financials",
                "server_id": srv_id,
                "tool_id": quote_tool_id,
                "company_id": comp_id,
            },
        )
        assert unauth_run.status_code == 403
        failed_runs = (
            await ac_a.get("/api/v1/data-processing/runs?status=failed", headers=headers_a)
        ).json()["items"]
        assert len(failed_runs) == 1

        # Approve & grant sec_tool -> run valid processing + calculation
        assert (
            await ac_a.post(f"/api/v1/mcp/tools/{sec_tool_id}/approve", headers=headers_a, json={})
        ).status_code == 200
        assert (
            await ac_a.post(
                "/api/v1/mcp/permissions",
                headers=headers_a,
                json={
                    "agent_identity": "data_processing_engine",
                    "server_id": srv_id,
                    "tool_id": sec_tool_id,
                    "permission_level": "execute",
                },
            )
        ).status_code == 201

        run_ok = (
            await ac_a.post(
                "/api/v1/data-processing/runs",
                headers=headers_a,
                json={
                    "domain": "sec_financials",
                    "server_id": srv_id,
                    "tool_id": sec_tool_id,
                    "arguments": {"scenario": "valid_fy2025"},
                    "company_id": comp_id,
                },
            )
        ).json()
        run_id = run_ok["id"]
        raw_id = run_ok["raw_record_id"]

        metrics_a = (
            await ac_a.get(f"/api/v1/financial-metrics?company_id={comp_id}", headers=headers_a)
        ).json()["items"]
        by_code = {m["metric_code"]: m["id"] for m in metrics_a}
        calc_ok = (
            await ac_a.post(
                "/api/v1/calculations",
                headers=headers_a,
                json={
                    "metric_name": "current_ratio",
                    "company_id": comp_id,
                    "observation_ids": [by_code["CURRENT_ASSETS"], by_code["CURRENT_LIABILITIES"]],
                },
            )
        ).json()
        calc_id = calc_ok["id"]
        val_id = (
            await ac_a.get(f"/api/v1/validation/results?run_id={run_id}", headers=headers_a)
        ).json()["items"][0]["id"]
        rec_id = (
            await ac_a.get(
                "/api/v1/reconciliation/conflicts?conflicts_only=false", headers=headers_a
            )
        ).json()["items"][0]["id"]

        # Viewer CAN inspect runs, raw-data, validation, reconciliation, calculations, provenance
        assert (
            await ac_viewer.get(f"/api/v1/data-processing/runs/{run_id}", headers=headers_v)
        ).status_code == 200
        assert (
            await ac_viewer.get(f"/api/v1/raw-data/{raw_id}", headers=headers_v)
        ).status_code == 200
        assert (
            await ac_viewer.get(f"/api/v1/calculations/{calc_id}", headers=headers_v)
        ).status_code == 200
        assert (
            await ac_viewer.get(f"/api/v1/provenance/calculation/{calc_id}", headers=headers_v)
        ).status_code == 200

        # Workspace B CANNOT read or calculate across Workspace A boundary (all 404)
        assert (
            await ac_b.get(f"/api/v1/data-processing/runs/{run_id}", headers=headers_b)
        ).status_code == 404
        assert (await ac_b.get(f"/api/v1/raw-data/{raw_id}", headers=headers_b)).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/validation/results/{val_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/reconciliation/{rec_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/calculations/{calc_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/provenance/calculation/{calc_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.post(
                "/api/v1/calculations",
                headers=headers_b,
                json={
                    "metric_name": "current_ratio",
                    "observation_ids": [by_code["CURRENT_ASSETS"], by_code["CURRENT_LIABILITIES"]],
                },
            )
        ).status_code == 404

        user_b_id = UUID(str(data_b["user"]["id"]))

    # Direct PostgreSQL RLS + append-only immutability verification via finpilot_app role
    runtime_engine = create_async_engine(live_settings.runtime_database_url, pool_pre_ping=True)
    factory = async_sessionmaker(bind=runtime_engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with factory() as db:
            await set_db_tenant_context(db, user_id=user_b_id, workspace_id=UUID(ws_b))
            for model in (
                RawDataRecord,
                DataProcessingRun,
                DataProcessingStage,
                ValidationResult,
                ReconciliationRecord,
                CalculationRecord,
                DataLineageLink,
            ):
                rows = (await db.scalars(select(model))).all()
                assert rows == [], f"RLS leaked rows on {model.__tablename__} into workspace B"

            # Verify finpilot_app role cannot mutate immutable raw_data_records
            try:
                await db.execute(
                    text("UPDATE raw_data_records SET content_hash = 'tampered' WHERE id = :id"),
                    {"id": UUID(raw_id)},
                )
                raise AssertionError(
                    "finpilot_app should not have UPDATE privilege on raw_data_records"
                )
            except DBAPIError:
                await db.rollback()
    finally:
        await runtime_engine.dispose()
