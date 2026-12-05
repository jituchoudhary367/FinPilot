"""Tests for Phase 3 models, schemas, decimal precision, constraints, and controlled enums."""

from collections.abc import Callable
from uuid import uuid4

from httpx import AsyncClient

from tests.conftest import register_and_get_headers


async def _setup_workspace_and_source(
    ac: AsyncClient, live_app: object
) -> tuple[dict[str, str], str]:
    _, csrf = await register_and_get_headers(
        ac, live_app, full_name="Model Tester", email_prefix="p3-model"
    )
    ws_resp = await ac.post(
        "/api/v1/workspaces",
        json={"name": f"Model WS {uuid4().hex[:6]}"},
        headers=csrf,
    )
    assert ws_resp.status_code == 201
    ws_id = str(ws_resp.json()["id"])
    headers = {**csrf, "X-Workspace-ID": ws_id}

    code = f"SEC_TEST_{uuid4().hex[:6].upper()}"
    live_app.state._test_created_source_codes.append(code)  # type: ignore[attr-defined]
    src_resp = await ac.post(
        "/api/v1/sources",
        json={
            "name": "SEC EDGAR Test",
            "provider_code": code,
            "description": "Official US SEC filings source",
            "source_type": "official_regulator",
            "trust_tier": "tier_1",
            "is_official_provider": True,
        },
        headers=headers,
    )
    assert src_resp.status_code == 201
    return headers, str(src_resp.json()["id"])


async def test_decimal_precision_multiple_securities_and_revisions(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Verify exact decimal precision, multi-security companies, and economic revisions."""
    async with make_live_client() as ac:
        headers, source_id = await _setup_workspace_and_source(ac, live_app)

        company_resp = await ac.post(
            "/api/v1/companies",
            json={
                "name": "Acme Holdings",
                "legal_name": "Acme Holdings Inc.",
                "sector": "INFORMATION_TECHNOLOGY",
                "industry": "SOFTWARE",
                "country": "US",
                "exchange": "NASDAQ",
                "currency": "USD",
                "identifiers": {"cik": "0000123456"},
            },
            headers=headers,
        )
        assert company_resp.status_code == 201
        company_id = str(company_resp.json()["id"])

        # Duplicate name + country in same workspace is rejected.
        dup_company = await ac.post(
            "/api/v1/companies",
            json={
                "name": "Acme Holdings",
                "sector": "INFORMATION_TECHNOLOGY",
                "industry": "SOFTWARE",
                "country": "US",
                "exchange": "NASDAQ",
                "currency": "USD",
            },
            headers=headers,
        )
        assert dup_company.status_code == 409

        # Multiple securities for one company are supported; duplicate ticker+exchange rejected.
        sec_one = await ac.post(
            "/api/v1/securities",
            json={
                "company_id": company_id,
                "ticker": "ACME",
                "exchange": "NASDAQ",
                "isin": "US0000000001",
                "currency": "USD",
                "security_type": "equity",
            },
            headers=headers,
        )
        sec_two = await ac.post(
            "/api/v1/securities",
            json={
                "company_id": company_id,
                "ticker": "ACME.L",
                "exchange": "LSE",
                "currency": "GBP",
                "security_type": "adr",
            },
            headers=headers,
        )
        assert sec_one.status_code == 201
        assert sec_two.status_code == 201
        sec_one_id = str(sec_one.json()["id"])

        dup_sec = await ac.post(
            "/api/v1/securities",
            json={
                "company_id": company_id,
                "ticker": "ACME",
                "exchange": "NASDAQ",
                "currency": "USD",
                "security_type": "equity",
            },
            headers=headers,
        )
        assert dup_sec.status_code == 409

        # Exact decimal precision preserved on FinancialMetric.
        metric_resp = await ac.post(
            "/api/v1/financial-metrics",
            json={
                "company_id": company_id,
                "metric_code": "REVENUE",
                "metric_name": "Total Revenue",
                "metric_type": "absolute",
                "value": "9876543210.123456",
                "original_value": "9876.543210",
                "unit": "currency",
                "currency": "USD",
                "period_start": "2025-01-01",
                "period_end": "2025-12-31",
                "reporting_period_type": "annual",
                "source_id": source_id,
            },
            headers=headers,
        )
        assert metric_resp.status_code == 201
        assert metric_resp.json()["value"] == "9876543210.123456"

        # MarketData OHLC & volume precision.
        mkt_resp = await ac.post(
            "/api/v1/market-data",
            json={
                "security_id": sec_one_id,
                "observation_timestamp": "2026-01-15T21:00:00Z",
                "open_price": "150.125000",
                "high_price": "155.750000",
                "low_price": "149.500000",
                "close_price": "154.250000",
                "volume": "1234567.2500",
                "currency": "USD",
                "data_frequency": "daily",
                "source_id": source_id,
            },
            headers=headers,
        )
        assert mkt_resp.status_code == 201
        assert mkt_resp.json()["close_price"] == "154.250000"

        # EconomicIndicator preserves revisions separately without overwriting history.
        rev1 = await ac.post(
            "/api/v1/economic-indicators",
            json={
                "indicator_code": "GDP_YOY",
                "indicator_name": "Real GDP Growth YoY",
                "country_code": "US",
                "geographic_scope": "country",
                "observation_period": "2025-Q4",
                "period_start": "2025-10-01",
                "period_end": "2025-12-31",
                "value": "2.350000",
                "unit": "percent",
                "frequency": "quarterly",
                "publication_date": "2026-01-29",
                "revision_number": 1,
                "source_id": source_id,
            },
            headers=headers,
        )
        rev2 = await ac.post(
            "/api/v1/economic-indicators",
            json={
                "indicator_code": "GDP_YOY",
                "indicator_name": "Real GDP Growth YoY",
                "country_code": "US",
                "geographic_scope": "country",
                "observation_period": "2025-Q4",
                "period_start": "2025-10-01",
                "period_end": "2025-12-31",
                "value": "2.410000",
                "unit": "percent",
                "frequency": "quarterly",
                "publication_date": "2026-02-27",
                "revision_number": 2,
                "source_id": source_id,
            },
            headers=headers,
        )
        assert rev1.status_code == 201
        assert rev2.status_code == 201
        list_econ = await ac.get("/api/v1/economic-indicators", headers=headers)
        assert list_econ.json()["total"] == 2


async def test_schema_validation_rejects_invalid_constraints(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Reject invalid reference codes, TTM without methodology, bad OHLC, and missing currency."""
    async with make_live_client() as ac:
        headers, source_id = await _setup_workspace_and_source(ac, live_app)

        # Invalid currency code.
        bad_company = await ac.post(
            "/api/v1/companies",
            json={
                "name": "Bad Currency Corp",
                "sector": "FINANCIALS",
                "industry": "BANKS",
                "country": "US",
                "exchange": "NYSE",
                "currency": "ZZZ",
            },
            headers=headers,
        )
        assert bad_company.status_code == 422

        good_company = await ac.post(
            "/api/v1/companies",
            json={
                "name": "Valid Bank",
                "sector": "FINANCIALS",
                "industry": "BANKS",
                "country": "US",
                "exchange": "NYSE",
                "currency": "USD",
            },
            headers=headers,
        )
        company_id = str(good_company.json()["id"])

        # TTM without methodology_notes rejected.
        bad_ttm = await ac.post(
            "/api/v1/financial-statements",
            json={
                "company_id": company_id,
                "statement_type": "income_statement",
                "reporting_period_type": "ttm",
                "fiscal_year": 2025,
                "period_start": "2025-01-01",
                "period_end": "2025-12-31",
                "publication_date": "2026-02-01",
                "currency": "USD",
                "source_id": source_id,
            },
            headers=headers,
        )
        assert bad_ttm.status_code == 422

        # Metric unit 'currency' without currency rejected.
        bad_metric = await ac.post(
            "/api/v1/financial-metrics",
            json={
                "company_id": company_id,
                "metric_code": "NET_INCOME",
                "metric_name": "Net Income",
                "metric_type": "absolute",
                "value": "100.000000",
                "unit": "currency",
                "period_start": "2025-01-01",
                "period_end": "2025-12-31",
                "reporting_period_type": "annual",
                "source_id": source_id,
            },
            headers=headers,
        )
        assert bad_metric.status_code == 422

        sec = await ac.post(
            "/api/v1/securities",
            json={
                "company_id": company_id,
                "ticker": "VBK",
                "exchange": "NYSE",
                "currency": "USD",
                "security_type": "equity",
            },
            headers=headers,
        )
        sec_id = str(sec.json()["id"])

        # OHLC invariant violation (low_price > high_price) rejected.
        bad_ohlc = await ac.post(
            "/api/v1/market-data",
            json={
                "security_id": sec_id,
                "observation_timestamp": "2026-01-15T21:00:00Z",
                "open_price": "100.000000",
                "high_price": "95.000000",
                "low_price": "98.000000",
                "close_price": "99.000000",
                "currency": "USD",
                "data_frequency": "daily",
                "source_id": source_id,
            },
            headers=headers,
        )
        assert bad_ohlc.status_code == 422
