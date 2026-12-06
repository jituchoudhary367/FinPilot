"""Phase 7 end-to-end multi-agent workflow tests backed by PostgreSQL, Phase 3/5 records & RLS."""

from collections.abc import Callable
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import text

from app.core.orchestration_types import ResearchWorkflowStatus
from tests.conftest import register_and_get_headers


async def _setup_workspace(
    ac: AsyncClient,
    live_app: object,
    prefix: str,
) -> tuple[dict[str, str], str, str]:
    reg, csrf_headers = await register_and_get_headers(
        ac, live_app, full_name=f"{prefix} Owner", email_prefix=prefix
    )
    ws_resp = await ac.post(
        "/api/v1/workspaces",
        json={"name": f"{prefix}-workspace"},
        headers=csrf_headers,
    )
    assert ws_resp.status_code == 201, ws_resp.text
    workspace_id = str(ws_resp.json()["id"])
    headers = {**csrf_headers, "X-Workspace-ID": workspace_id}
    return headers, workspace_id, str(reg["user"]["id"])


async def _seed_workspace_financial_world(
    ac: AsyncClient,
    live_app: object,
    headers: dict[str, str],
) -> dict[str, str]:
    """Create verified Phase 3/5 records cleanly via existing REST endpoints."""
    src_code = f"P7_SRC_{uuid4().hex[:6].upper()}"
    live_app.state._test_created_source_codes.append(src_code)  # type: ignore[attr-defined]
    src_resp = await ac.post(
        "/api/v1/sources",
        headers=headers,
        json={
            "name": "Phase 7 Authoritative Filings",
            "provider_code": src_code,
            "description": "Primary SEC & macro filings for Phase 7 research tests",
            "source_type": "official_regulator",
            "trust_tier": "tier_1",
            "is_official_provider": True,
        },
    )
    assert src_resp.status_code == 201, src_resp.text
    source_id = str(src_resp.json()["id"])

    content_hash = "a" * 64
    ev_resp = await ac.post(
        "/api/v1/evidence",
        headers=headers,
        json={
            "source_id": source_id,
            "evidence_type": "regulatory_filing",
            "entity_type": "company",
            "title": "Acme Technologies FY2025 Form 10-K",
            "publication_date": "2026-02-15",
            "retrieval_timestamp": "2026-03-01T10:00:00Z",
            "content_hash": content_hash,
            "excerpt": "Verified revenue, profitability, liquidity, and macro dataset.",
        },
    )
    assert ev_resp.status_code == 201, ev_resp.text
    evidence_id = str(ev_resp.json()["id"])

    val_resp = await ac.post(
        f"/api/v1/evidence/{evidence_id}/validate",
        headers=headers,
        json={
            "expected_content_hash": content_hash,
            "validation_notes": "Verified SHA-256 checksum for Phase 7 benchmark.",
        },
    )
    assert val_resp.status_code == 200, val_resp.text

    comp_resp = await ac.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Acme Technologies",
            "sector": "INFORMATION_TECHNOLOGY",
            "industry": "SOFTWARE",
            "country": "US",
            "exchange": "NASDAQ",
            "currency": "USD",
            "description": "Enterprise cloud software platform.",
        },
    )
    assert comp_resp.status_code == 201, comp_resp.text
    company_id = str(comp_resp.json()["id"])

    sec_resp = await ac.post(
        "/api/v1/securities",
        headers=headers,
        json={
            "company_id": company_id,
            "ticker": "ACME",
            "exchange": "NASDAQ",
            "currency": "USD",
            "security_type": "equity",
        },
    )
    assert sec_resp.status_code == 201, sec_resp.text
    security_id = str(sec_resp.json()["id"])

    # Create verified annual FinancialStatement & FinancialMetrics.
    stmt_resp = await ac.post(
        "/api/v1/financial-statements",
        headers=headers,
        json={
            "company_id": company_id,
            "statement_type": "income_statement",
            "reporting_period_type": "annual",
            "fiscal_year": 2025,
            "period_start": "2025-01-01",
            "period_end": "2025-12-31",
            "publication_date": "2026-02-15",
            "currency": "USD",
            "source_id": source_id,
            "evidence_id": evidence_id,
        },
    )
    assert stmt_resp.status_code == 201, stmt_resp.text
    statement_id = str(stmt_resp.json()["id"])

    metric_ids: dict[str, str] = {}
    metric_specs = [
        ("REVENUE", "Revenue", "absolute", "1200.000000"),
        ("GROSS_PROFIT", "Gross Profit", "absolute", "840.000000"),
        ("OPERATING_INCOME", "Operating Income", "absolute", "300.000000"),
        ("NET_INCOME", "Net Income", "absolute", "240.000000"),
        ("CURRENT_ASSETS", "Current Assets", "absolute", "500.000000"),
        ("CURRENT_LIABILITIES", "Current Liabilities", "absolute", "250.000000"),
        ("TOTAL_DEBT", "Total Debt", "absolute", "200.000000"),
        ("SHAREHOLDERS_EQUITY", "Shareholders Equity", "absolute", "800.000000"),
        ("OPERATING_CASH_FLOW", "Operating Cash Flow", "absolute", "290.000000"),
        ("CAPITAL_EXPENDITURE", "Capital Expenditure", "absolute", "50.000000"),
    ]
    for code, name, mtype, val in metric_specs:
        m_resp = await ac.post(
            "/api/v1/financial-metrics",
            headers=headers,
            json={
                "company_id": company_id,
                "statement_id": statement_id,
                "metric_code": code,
                "metric_name": name,
                "metric_type": mtype,
                "value": val,
                "unit": "currency",
                "currency": "USD",
                "period_start": "2025-01-01",
                "period_end": "2025-12-31",
                "reporting_period_type": "annual",
                "source_id": source_id,
                "evidence_id": evidence_id,
            },
        )
        assert m_resp.status_code == 201, m_resp.text
        metric_ids[code] = str(m_resp.json()["id"])

    # Create persisted Phase 5 deterministic CalculationRecord for gross_profit_margin.
    calc_resp = await ac.post(
        "/api/v1/calculations",
        headers=headers,
        json={
            "metric_name": "gross_profit_margin",
            "company_id": company_id,
            "evidence_id": evidence_id,
            "observation_ids": [metric_ids["GROSS_PROFIT"], metric_ids["REVENUE"]],
        },
    )
    assert calc_resp.status_code == 201, calc_resp.text
    calc_id = str(calc_resp.json()["id"])

    # Market bars (6 daily bars for volatility/drawdown).
    closes = ["100.00", "104.00", "101.00", "106.00", "110.00", "112.00"]
    for idx, c_val in enumerate(closes, start=10):
        md_resp = await ac.post(
            "/api/v1/market-data",
            headers=headers,
            json={
                "security_id": security_id,
                "observation_timestamp": f"2026-03-{idx}T16:00:00Z",
                "open_price": c_val,
                "high_price": c_val,
                "low_price": c_val,
                "close_price": c_val,
                "volume": "1500000",
                "currency": "USD",
                "data_frequency": "daily",
                "source_id": source_id,
                "evidence_id": evidence_id,
            },
        )
        assert md_resp.status_code == 201, md_resp.text

    # Economic indicators with revision.
    for rev, val in ((1, "2.500000"), (2, "2.800000")):
        eco_resp = await ac.post(
            "/api/v1/economic-indicators",
            headers=headers,
            json={
                "indicator_code": "REAL_GDP_GROWTH",
                "indicator_name": "US Real GDP Growth",
                "country_code": "US",
                "geographic_scope": "country",
                "observation_period": "2026-Q1",
                "value": val,
                "unit": "percent",
                "frequency": "quarterly",
                "publication_date": "2026-04-25",
                "revision_number": rev,
                "source_id": source_id,
                "evidence_id": evidence_id,
            },
        )
        assert eco_resp.status_code == 201, eco_resp.text

    # Portfolio + Holding.
    port_resp = await ac.post(
        "/api/v1/portfolios",
        headers=headers,
        json={"name": "Core Tech Allocation", "base_currency": "USD"},
    )
    assert port_resp.status_code == 201, port_resp.text
    portfolio_id = str(port_resp.json()["id"])

    hold_resp = await ac.post(
        f"/api/v1/portfolios/{portfolio_id}/holdings",
        headers=headers,
        json={
            "security_id": security_id,
            "quantity": "100",
            "average_purchase_price": "95.00",
            "currency": "USD",
        },
    )
    assert hold_resp.status_code == 201, hold_resp.text

    return {
        "source_id": source_id,
        "evidence_id": evidence_id,
        "company_id": company_id,
        "security_id": security_id,
        "portfolio_id": portfolio_id,
        "calculation_id": calc_id,
    }


async def test_phase7_all_six_research_workflows_and_portfolio_skip_rule(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Exercise all six workflow types end-to-end via Phase 6 Orchestrator & Phase 3/5 DB data."""
    async with make_live_client() as ac, make_live_client() as ac_other:
        headers, ws_id, _uid = await _setup_workspace(ac, live_app, "p7-e2e")
        other_headers, _other_ws, _ = await _setup_workspace(ac_other, live_app, "p7-iso")
        ids = await _seed_workspace_financial_world(ac, live_app, headers)

        # 1. Company research
        r_comp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Research market position for Acme Technologies",
                "research_category": "company_research",
                "target_company_id": ids["company_id"],
                "evidence_ids": [ids["evidence_id"]],
            },
        )
        assert r_comp.status_code == 201, r_comp.text
        d_comp = r_comp.json()
        assert d_comp["run"]["status"] == ResearchWorkflowStatus.COMPLETED
        mkt_out = next(o for o in d_comp["outputs"] if o["agent_type"] == "market_research")
        assert mkt_out["findings"]
        assert "12.000000" in str(mkt_out) or "112.00" in str(mkt_out)

        # 2. Financial performance
        r_fin = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Evaluate FY2025 margins and cash flow for Acme",
                "research_category": "financial_performance",
                "target_company_id": ids["company_id"],
                "calculation_ids": [ids["calculation_id"]],
            },
        )
        assert r_fin.status_code == 201, r_fin.text
        d_fin = r_fin.json()
        assert d_fin["run"]["status"] == ResearchWorkflowStatus.COMPLETED
        fin_exec = next(o for o in d_fin["outputs"] if o["agent_type"] == "financial_statement")
        assert any(ids["calculation_id"] == cid for cid in fin_exec["calculation_refs"])

        # 3. Risk analysis
        r_risk = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Assess risk profile for Acme Technologies",
                "research_category": "risk_analysis",
                "target_company_id": ids["company_id"],
            },
        )
        assert r_risk.status_code == 201, r_risk.text
        d_risk = r_risk.json()
        assert d_risk["run"]["status"] == ResearchWorkflowStatus.COMPLETED
        assert any(o["agent_type"] == "risk_analysis" for o in d_risk["outputs"])

        # 4a. Portfolio analysis WITH supplied portfolio -> executes PortfolioAnalysisAgent
        r_port = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Analyze portfolio concentration and risk",
                "research_category": "portfolio_analysis",
                "target_portfolio_id": ids["portfolio_id"],
            },
        )
        assert r_port.status_code == 201, r_port.text
        d_port = r_port.json()
        assert d_port["run"]["status"] == ResearchWorkflowStatus.COMPLETED
        assert "portfolio_analysis" in d_port["plan"]["selected_agents"]
        assert any(o["agent_type"] == "portfolio_analysis" for o in d_port["outputs"])

        # 4b. Portfolio analysis WITHOUT supplied portfolio -> skips PortfolioAnalysisAgent cleanly
        r_no_port = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Analyze portfolio without specifying holdings",
                "research_category": "portfolio_analysis",
            },
        )
        assert r_no_port.status_code == 201, r_no_port.text
        assert "portfolio_analysis" in r_no_port.json()["plan"]["skipped_agents"]

        # 5. Economic research
        r_econ = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Evaluate US macro GDP revisions",
                "research_category": "macroeconomic_research",
                "target_company_id": ids["company_id"],
            },
        )
        assert r_econ.status_code == 201, r_econ.text
        assert r_econ.json()["run"]["status"] == ResearchWorkflowStatus.COMPLETED

        # 6. Full research combining specialists -> Risk -> Investment Committee
        r_full = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": (
                    "Full comprehensive investment research for Acme Technologies "
                    "and Core Tech portfolio"
                ),
                "research_category": "comprehensive_investment_research",
                "target_company_id": ids["company_id"],
                "target_portfolio_id": ids["portfolio_id"],
                "evidence_ids": [ids["evidence_id"]],
                "calculation_ids": [ids["calculation_id"]],
            },
        )
        assert r_full.status_code == 201, r_full.text
        d_full = r_full.json()
        assert d_full["run"]["status"] == ResearchWorkflowStatus.COMPLETED
        output_types = {o["agent_type"] for o in d_full["outputs"]}
        assert output_types == {
            "market_research",
            "financial_statement",
            "economic_research",
            "portfolio_analysis",
            "risk_analysis",
            "investment_committee",
        }
        ic_out = next(o for o in d_full["outputs"] if o["agent_type"] == "investment_committee")
        assert ic_out["findings"]
        assert any(ref.get("evidence_id") == ids["evidence_id"] for ref in ic_out["evidence_refs"])

        # Cross-workspace isolation verification on seeded portfolio & run.
        cross_port = await ac_other.post(
            "/api/v1/research",
            headers=other_headers,
            json={
                "query": "Cross tenant portfolio probe",
                "research_category": "portfolio_analysis",
                "target_portfolio_id": ids["portfolio_id"],
            },
        )
        assert cross_port.status_code == 404
        cross_run = await ac_other.get(
            f"/api/v1/research/{d_full['run']['id']}", headers=other_headers
        )
        assert cross_run.status_code == 404

        # Verify workspace_id persisted faithfully under Postgres.
        session_factory = live_app.state.db_session_factory  # type: ignore[attr-defined]
        async with session_factory() as admin_check:
            cnt = await admin_check.scalar(
                text("SELECT count(*) FROM research_runs WHERE workspace_id = :wid"),
                {"wid": UUID(ws_id)},
            )
            assert cnt == 0  # finpilot_app without SET LOCAL GUC sees zero rows under FORCE RLS!
