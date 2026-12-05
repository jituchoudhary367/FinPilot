"""Phase 5 end-to-end integration tests: pipeline, reconciliation, calculations, lineage."""

from collections.abc import Callable
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.financial_metric import FinancialMetric
from tests.conftest import register_and_get_headers


async def _bootstrap_processing_workspace(
    ac: AsyncClient,
    live_app: object,
    prefix: str,
) -> tuple[dict[str, str], str, str, str, str, str]:
    """Create workspace, sources, company, security, mock MCP server, approved tools, and grants."""
    _, csrf = await register_and_get_headers(
        ac, live_app, full_name=f"{prefix} Owner", email_prefix=prefix
    )
    ws_id = str(
        (await ac.post("/api/v1/workspaces", json={"name": f"{prefix}-ws"}, headers=csrf)).json()[
            "id"
        ]
    )
    headers = {**csrf, "X-Workspace-ID": ws_id}

    src_code_a = f"SEC_TEST_{uuid4().hex[:6].upper()}"
    src_code_b = f"AV_TEST_{uuid4().hex[:6].upper()}"
    live_app.state._test_created_source_codes.extend([src_code_a, src_code_b])  # type: ignore[attr-defined]

    src_a_id = str(
        (
            await ac.post(
                "/api/v1/sources",
                headers=headers,
                json={
                    "name": "SEC Test Source",
                    "provider_code": src_code_a,
                    "description": "Primary test SEC regulatory source",
                    "source_type": "official_regulator",
                    "trust_tier": "tier_1",
                    "is_official_provider": True,
                },
            )
        ).json()["id"]
    )
    src_b_id = str(
        (
            await ac.post(
                "/api/v1/sources",
                headers=headers,
                json={
                    "name": "Vendor Test Source",
                    "provider_code": src_code_b,
                    "description": "Secondary vendor source",
                    "source_type": "market_data_provider",
                    "trust_tier": "tier_2",
                    "is_official_provider": False,
                },
            )
        ).json()["id"]
    )

    company_id = str(
        (
            await ac.post(
                "/api/v1/companies",
                headers=headers,
                json={
                    "name": f"TestCorp {prefix}",
                    "sector": "INFORMATION_TECHNOLOGY",
                    "industry": "SOFTWARE",
                    "country": "US",
                    "exchange": "NASDAQ",
                    "currency": "USD",
                },
            )
        ).json()["id"]
    )
    security_id = str(
        (
            await ac.post(
                "/api/v1/securities",
                headers=headers,
                json={
                    "company_id": company_id,
                    "ticker": "AAPL",
                    "exchange": "NASDAQ",
                    "currency": "USD",
                    "security_type": "equity",
                },
            )
        ).json()["id"]
    )

    srv_resp = await ac.post(
        "/api/v1/mcp/servers",
        headers=headers,
        json={
            "name": f"mock-proc-srv-{prefix}",
            "provider_code": "SEC_EDGAR",
            "description": "Mock MCP server exposing SEC, market, and economic tools",
            "server_type": "internal_adapter",
            "transport_type": "stdio",
            "connection_config": {
                "command": "python",
                "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
            },
            "provider_category": "official_regulator",
            "source_id": src_a_id,
            "trust_tier": "tier_1",
            "cache_ttl_seconds": 0,
        },
    )
    assert srv_resp.status_code == 201, srv_resp.text
    server_id = str(srv_resp.json()["id"])

    disc = (await ac.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=headers)).json()
    for tool in disc["tools"]:
        if tool["tool_name"] in (
            "get_sec_company_facts",
            "get_market_bars",
            "get_economic_observations",
        ):
            tid = tool["id"]
            assert (
                await ac.post(f"/api/v1/mcp/tools/{tid}/approve", headers=headers, json={})
            ).status_code == 200
            assert (
                await ac.post(
                    "/api/v1/mcp/permissions",
                    headers=headers,
                    json={
                        "agent_identity": "data_processing_engine",
                        "server_id": server_id,
                        "tool_id": tid,
                        "permission_level": "execute",
                    },
                )
            ).status_code == 201

    return headers, ws_id, server_id, company_id, security_id, src_b_id


async def test_full_end_to_end_pipeline_reconciliation_calculations_and_lineage(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Exercise Phase 5 pipeline, restatement, conflicts, Decimal math, lineage, idempotency."""
    async with make_live_client() as ac:
        (
            headers,
            ws_id,
            server_id,
            company_id,
            security_id,
            src_b_id,
        ) = await _bootstrap_processing_workspace(ac, live_app, "p5-e2e")

        # 1. Run FY2024 opening balance acquisition & processing
        r24 = await ac.post(
            "/api/v1/data-processing/runs",
            headers=headers,
            json={
                "domain": "sec_financials",
                "server_id": server_id,
                "tool_name": "get_sec_company_facts",
                "arguments": {"scenario": "valid_fy2024"},
                "company_id": company_id,
            },
        )
        assert r24.status_code == 201, r24.text
        assert r24.json()["status"] == "validated"
        assert len(r24.json()["stages"]) == 5

        # 2. Run FY2025 full SEC statements acquisition & processing
        r25_payload = {
            "domain": "sec_financials",
            "server_id": server_id,
            "tool_name": "get_sec_company_facts",
            "arguments": {"scenario": "valid_fy2025"},
            "company_id": company_id,
        }
        r25 = await ac.post("/api/v1/data-processing/runs", headers=headers, json=r25_payload)
        assert r25.status_code == 201, r25.text
        r25_json = r25.json()
        assert r25_json["status"] == "validated"
        assert r25_json["idempotent_replay"] is False
        raw_fy25_id = r25_json["raw_record_id"]

        # Verify immutable RawDataRecord accessible via API
        raw_resp = await ac.get(f"/api/v1/raw-data/{raw_fy25_id}", headers=headers)
        assert raw_resp.status_code == 200
        assert raw_resp.json()["version"] == 1
        assert raw_resp.json()["content_hash"]

        # Verify idempotent replay returns same run ID cleanly without duplicate records
        r25_replay = await ac.post(
            "/api/v1/data-processing/runs", headers=headers, json=r25_payload
        )
        assert r25_replay.status_code == 200, r25_replay.text
        assert r25_replay.json()["id"] == r25_json["id"]
        assert r25_replay.json()["idempotent_replay"] is True

        # 3. Acquire & process market data + economic data
        mkt_run = await ac.post(
            "/api/v1/data-processing/runs",
            headers=headers,
            json={
                "domain": "market_data",
                "server_id": server_id,
                "tool_name": "get_market_bars",
                "arguments": {"scenario": "valid"},
                "security_id": security_id,
            },
        )
        assert mkt_run.status_code == 201, mkt_run.text
        assert mkt_run.json()["status"] == "validated"

        econ_run = await ac.post(
            "/api/v1/data-processing/runs",
            headers=headers,
            json={
                "domain": "economic_data",
                "server_id": server_id,
                "tool_name": "get_economic_observations",
                "arguments": {"series_id": "GDP"},
            },
        )
        assert econ_run.status_code == 201, econ_run.text
        assert econ_run.json()["status"] == "validated"

        # Verify promoted Phase 3 records via API and resolve metric IDs for calculation benchmark
        metrics = (
            await ac.get(
                f"/api/v1/financial-metrics?company_id={company_id}&limit=100", headers=headers
            )
        ).json()["items"]
        assert len(metrics) == 18  # 2 from FY2024 + 16 from FY2025

        fy25_by_code = {
            m["metric_code"]: m["id"] for m in metrics if m["period_end"] == "2025-12-31"
        }
        fy24_by_code = {
            m["metric_code"]: m["id"] for m in metrics if m["period_end"] == "2024-12-31"
        }
        mkt_items = (
            await ac.get(f"/api/v1/market-data?security_id={security_id}", headers=headers)
        ).json()["items"]
        assert len(mkt_items) == 1
        mkt_id = mkt_items[0]["id"]

        # 4. Run deterministic calculations through API using promoted DB observations
        gpm = await ac.post(
            "/api/v1/calculations",
            headers=headers,
            json={
                "metric_name": "gross_profit_margin",
                "company_id": company_id,
                "observation_ids": [fy25_by_code["GROSS_PROFIT"], fy25_by_code["REVENUE"]],
            },
        )
        assert gpm.status_code == 201, gpm.text
        assert gpm.json()["status"] == "valid"
        assert gpm.json()["output_value"] == "42.000000"

        roe = await ac.post(
            "/api/v1/calculations",
            headers=headers,
            json={
                "metric_name": "return_on_equity",
                "company_id": company_id,
                "input_observation_map": {
                    "net_income": fy25_by_code["NET_INCOME"],
                    "shareholders_equity_opening": fy24_by_code["SHAREHOLDERS_EQUITY"],
                    "shareholders_equity_closing": fy25_by_code["SHAREHOLDERS_EQUITY"],
                },
            },
        )
        assert roe.status_code == 201, roe.text
        assert roe.json()["output_value"] == "18.000000"

        pe = await ac.post(
            "/api/v1/calculations",
            headers=headers,
            json={
                "metric_name": "price_to_earnings",
                "company_id": company_id,
                "security_id": security_id,
                "input_observation_map": {
                    "market_price": mkt_id,
                    "earnings_per_share": fy25_by_code["EARNINGS_PER_SHARE"],
                },
            },
        )
        assert pe.status_code == 201, pe.text
        assert pe.json()["output_value"] == "15.000000"
        calc_id = pe.json()["id"]

        # Reject silent substitution of TOTAL_LIABILITIES for TOTAL_DEBT
        bad_debt = await ac.post(
            "/api/v1/calculations",
            headers=headers,
            json={
                "metric_name": "debt_to_equity",
                "company_id": company_id,
                "input_observation_map": {
                    "total_debt": fy25_by_code["TOTAL_LIABILITIES"],
                    "shareholders_equity": fy25_by_code["SHAREHOLDERS_EQUITY"],
                },
            },
        )
        assert bad_debt.status_code == 422
        assert bad_debt.json()["error"]["code"] == "invalid_debt_substitution"

        # 5. Reconstruct full end-to-end lineage for calculation & financial metric
        calc_lin = await ac.get(f"/api/v1/provenance/calculation/{calc_id}", headers=headers)
        assert calc_lin.status_code == 200, calc_lin.text
        lin_body = calc_lin.json()
        assert len(lin_body["calculations"]) == 1
        assert len(lin_body["raw_records"]) == 2  # SEC FY25 + Market bar!
        assert len(lin_body["gateway_execution_ids"]) == 2
        assert len(lin_body["evidence_ids"]) == 2

        rev_lin = await ac.get(
            f"/api/v1/provenance/financial_metric/{fy25_by_code['REVENUE']}", headers=headers
        )
        assert rev_lin.status_code == 200
        assert len(rev_lin.json()["validation_results"]) >= 1

        # 6. Competing source conflict detection (source_b vs source_a on FY25 Revenue)
        conflict_run = await ac.post(
            "/api/v1/data-processing/runs",
            headers=headers,
            json={
                "domain": "sec_financials",
                "server_id": server_id,
                "tool_name": "get_sec_company_facts",
                "arguments": {"scenario": "conflicting_source"},
                "company_id": company_id,
                "source_id": src_b_id,
            },
        )
        assert conflict_run.status_code == 201, conflict_run.text
        conflicts = (await ac.get("/api/v1/reconciliation/conflicts", headers=headers)).json()[
            "items"
        ]
        assert any(c["conflict_status"] == "unresolved_conflict" for c in conflicts)

        # Verify BOTH conflicting Revenue observations preserved in financial_metrics
        async with db_admin_session_factory() as db:
            rev_rows = list(
                (
                    await db.scalars(
                        select(FinancialMetric).where(
                            FinancialMetric.workspace_id == UUID(ws_id),
                            FinancialMetric.company_id == UUID(company_id),
                            FinancialMetric.metric_code == "REVENUE",
                        )
                    )
                ).all()
            )
            assert len(rev_rows) == 2

        # 7. Restatement (10-K/A) from same source_a preserves history and emits v2 raw record
        restate_run = await ac.post(
            "/api/v1/data-processing/runs",
            headers=headers,
            json={
                "domain": "sec_financials",
                "server_id": server_id,
                "tool_name": "get_sec_company_facts",
                "arguments": {"scenario": "restated_10ka"},
                "company_id": company_id,
                "supersedes_raw_record_id": raw_fy25_id,
            },
        )
        assert restate_run.status_code == 201, restate_run.text
        raw_v2 = (
            await ac.get(f"/api/v1/raw-data/{restate_run.json()['raw_record_id']}", headers=headers)
        ).json()
        assert raw_v2["version"] == 2
        assert raw_v2["supersedes_raw_record_id"] == raw_fy25_id

        conflicts_after = (
            await ac.get("/api/v1/reconciliation/conflicts", headers=headers)
        ).json()["items"]
        restated_rec = next(c for c in conflicts_after if c["conflict_status"] == "restated")
        assert restated_rec["comparison_criteria"]["prior_value"] == "1000000000.000000"
        assert restated_rec["comparison_criteria"]["new_value"] == "1025000000"


async def test_validation_blocking_partial_failures_and_requires_review(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Invalid and unmapped metrics never enter validated tables while remaining auditable."""
    async with make_live_client() as ac:
        headers, _, server_id, company_id, security_id, _ = await _bootstrap_processing_workspace(
            ac, live_app, "p5-val"
        )

        # 1. Company extension / ambiguous -> run ends in requires_review, 0 rows promoted
        rev_run = await ac.post(
            "/api/v1/data-processing/runs",
            headers=headers,
            json={
                "domain": "sec_financials",
                "server_id": server_id,
                "tool_name": "get_sec_company_facts",
                "arguments": {"scenario": "ambiguous_and_extension"},
                "company_id": company_id,
            },
        )
        assert rev_run.status_code == 201, rev_run.text
        assert rev_run.json()["status"] == "requires_review"

        val_items = (
            await ac.get(
                f"/api/v1/validation/results?run_id={rev_run.json()['id']}", headers=headers
            )
        ).json()["items"]
        assert len(val_items) == 1
        assert val_items[0]["validation_status"] == "requires_review"

        # 0 metrics promoted to validated table
        metrics_check = (
            await ac.get(f"/api/v1/financial-metrics?company_id={company_id}", headers=headers)
        ).json()["items"]
        assert metrics_check == []

        # 2. Invalid OHLC market bar -> blocked from market_data table
        bad_mkt = await ac.post(
            "/api/v1/data-processing/runs",
            headers=headers,
            json={
                "domain": "market_data",
                "server_id": server_id,
                "tool_name": "get_market_bars",
                "arguments": {"scenario": "invalid_ohlc"},
                "security_id": security_id,
            },
        )
        assert bad_mkt.status_code == 201, bad_mkt.text
        bad_mkt_vals = (
            await ac.get(
                f"/api/v1/validation/results?run_id={bad_mkt.json()['id']}", headers=headers
            )
        ).json()["items"]
        assert bad_mkt_vals[0]["validation_status"] == "invalid"
        assert (
            await ac.get(f"/api/v1/market-data?security_id={security_id}", headers=headers)
        ).json()["items"] == []

        # 3. Partial batch failure: valid REVENUE passes, negative TOTAL_ASSETS blocked cleanly
        partial_run = await ac.post(
            "/api/v1/data-processing/runs",
            headers=headers,
            json={
                "domain": "sec_financials",
                "server_id": server_id,
                "tool_name": "get_sec_company_facts",
                "arguments": {"scenario": "partial_malformed"},
                "company_id": company_id,
            },
        )
        assert partial_run.status_code == 201, partial_run.text
        assert partial_run.json()["summary"]["has_partial_failures"] is True
        promoted_partial = (
            await ac.get(f"/api/v1/financial-metrics?company_id={company_id}", headers=headers)
        ).json()["items"]
        assert [m["metric_code"] for m in promoted_partial] == ["REVENUE"]
