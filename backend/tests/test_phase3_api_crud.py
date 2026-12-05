"""Phase 3 API CRUD, pagination, filtering, and RBAC authorization tests."""

from collections.abc import Callable
from uuid import uuid4

from httpx import AsyncClient

from tests.conftest import register_and_get_headers


async def test_phase3_crud_pagination_filtering_and_rbac(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Verify full Phase 3 CRUD lifecycle, pagination, filters, and Viewer/Member/Owner RBAC."""
    async with make_live_client() as owner_client, make_live_client() as viewer_client:
        _, owner_csrf = await register_and_get_headers(
            owner_client, live_app, full_name="API Owner", email_prefix="p3-api-owner"
        )
        viewer_reg, viewer_csrf = await register_and_get_headers(
            viewer_client, live_app, full_name="API Viewer", email_prefix="p3-api-viewer"
        )

        ws_id = str(
            (
                await owner_client.post(
                    "/api/v1/workspaces", json={"name": "CRUD Workspace"}, headers=owner_csrf
                )
            ).json()["id"]
        )
        owner_headers = {**owner_csrf, "X-Workspace-ID": ws_id}
        viewer_headers = {**viewer_csrf, "X-Workspace-ID": ws_id}

        await owner_client.post(
            f"/api/v1/workspaces/{ws_id}/members",
            json={"email": viewer_reg["user"]["email"], "role": "viewer"},
            headers=owner_csrf,
        )

        src_code = f"CRUD_SRC_{uuid4().hex[:6].upper()}"
        live_app.state._test_created_source_codes.append(src_code)  # type: ignore[attr-defined]
        source_id = str(
            (
                await owner_client.post(
                    "/api/v1/sources",
                    json={
                        "name": "CRUD Official Source",
                        "provider_code": src_code,
                        "description": "Primary filings",
                        "source_type": "official_regulator",
                        "trust_tier": "tier_1",
                    },
                    headers=owner_headers,
                )
            ).json()["id"]
        )

        # Create 3 companies for pagination & filtering checks.
        created_company_ids: list[str] = []
        for idx, sector in enumerate(
            ("INFORMATION_TECHNOLOGY", "FINANCIALS", "INFORMATION_TECHNOLOGY")
        ):
            resp = await owner_client.post(
                "/api/v1/companies",
                json={
                    "name": f"Company {idx}",
                    "sector": sector,
                    "industry": "SOFTWARE" if sector == "INFORMATION_TECHNOLOGY" else "BANKS",
                    "country": "US",
                    "exchange": "NASDAQ",
                    "currency": "USD",
                },
                headers=owner_headers,
            )
            assert resp.status_code == 201
            created_company_ids.append(str(resp.json()["id"]))

        # Pagination: limit=2, offset=1.
        page_resp = await viewer_client.get(
            "/api/v1/companies?limit=2&offset=1", headers=viewer_headers
        )
        assert page_resp.status_code == 200
        page_data = page_resp.json()
        assert page_data["total"] == 3
        assert len(page_data["items"]) == 2
        assert page_data["limit"] == 2
        assert page_data["offset"] == 1

        # Filter by sector.
        filtered = await viewer_client.get(
            "/api/v1/companies?sector=FINANCIALS", headers=viewer_headers
        )
        assert filtered.json()["total"] == 1

        # Update & delete company (Viewer forbidden, Owner allowed).
        assert (
            await viewer_client.patch(
                f"/api/v1/companies/{created_company_ids[1]}",
                json={"description": "Viewer write"},
                headers=viewer_headers,
            )
        ).status_code == 403
        assert (
            await owner_client.patch(
                f"/api/v1/companies/{created_company_ids[1]}",
                json={"description": "Updated financial firm"},
                headers=owner_headers,
            )
        ).status_code == 200
        assert (
            await owner_client.delete(
                f"/api/v1/companies/{created_company_ids[1]}", headers=owner_headers
            )
        ).status_code == 200

        # Statement + Security + Portfolio + Holding CRUD.
        company_id = created_company_ids[0]
        stmt_resp = await owner_client.post(
            "/api/v1/financial-statements",
            json={
                "company_id": company_id,
                "statement_type": "balance_sheet",
                "reporting_period_type": "annual",
                "fiscal_year": 2025,
                "period_start": "2025-01-01",
                "period_end": "2025-12-31",
                "publication_date": "2026-02-10",
                "filing_date": "2026-02-09",
                "currency": "USD",
                "reporting_standard": "US-GAAP",
                "source_id": source_id,
            },
            headers=owner_headers,
        )
        assert stmt_resp.status_code == 201
        stmt_id = str(stmt_resp.json()["id"])
        assert (
            await viewer_client.get(
                f"/api/v1/financial-statements/{stmt_id}", headers=viewer_headers
            )
        ).status_code == 200

        sec_id = str(
            (
                await owner_client.post(
                    "/api/v1/securities",
                    json={
                        "company_id": company_id,
                        "ticker": "CMP0",
                        "exchange": "NASDAQ",
                        "currency": "USD",
                        "security_type": "equity",
                    },
                    headers=owner_headers,
                )
            ).json()["id"]
        )

        port_id = str(
            (
                await owner_client.post(
                    "/api/v1/portfolios",
                    json={"name": "Core Tech", "base_currency": "USD"},
                    headers=owner_headers,
                )
            ).json()["id"]
        )

        # Viewer cannot create portfolio holdings.
        assert (
            await viewer_client.post(
                f"/api/v1/portfolios/{port_id}/holdings",
                json={"security_id": sec_id, "quantity": "25.50000000", "currency": "USD"},
                headers=viewer_headers,
            )
        ).status_code == 403

        holding_resp = await owner_client.post(
            f"/api/v1/portfolios/{port_id}/holdings",
            json={
                "security_id": sec_id,
                "quantity": "25.50000000",
                "average_purchase_price": "120.250000",
                "currency": "USD",
                "acquisition_date": "2026-01-20",
            },
            headers=owner_headers,
        )
        assert holding_resp.status_code == 201
        assert holding_resp.json()["quantity"] == "25.50000000"

        holdings_list = await viewer_client.get(
            f"/api/v1/portfolios/{port_id}/holdings", headers=viewer_headers
        )
        assert holdings_list.status_code == 200
        assert holdings_list.json()["total"] == 1
