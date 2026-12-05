"""Tests for Phase 3 source registry, trust tiers, evidence provenance, and ingestion metadata."""

from collections.abc import Callable
from uuid import uuid4

from httpx import AsyncClient

from tests.conftest import register_and_get_headers


async def test_source_registry_trust_tiers_and_evidence_lifecycle(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Verify source classification, activation controls, evidence hash validation, and metadata."""
    async with make_live_client() as owner_client, make_live_client() as member_client:
        _, owner_csrf = await register_and_get_headers(
            owner_client, live_app, full_name="Source Owner", email_prefix="p3-src-owner"
        )
        member_reg, member_csrf = await register_and_get_headers(
            member_client, live_app, full_name="Source Member", email_prefix="p3-src-mem"
        )

        ws_resp = await owner_client.post(
            "/api/v1/workspaces",
            json={"name": f"Provenance WS {uuid4().hex[:6]}"},
            headers=owner_csrf,
        )
        ws_id = str(ws_resp.json()["id"])
        owner_headers = {**owner_csrf, "X-Workspace-ID": ws_id}
        member_headers = {**member_csrf, "X-Workspace-ID": ws_id}

        await owner_client.post(
            f"/api/v1/workspaces/{ws_id}/members",
            json={"email": member_reg["user"]["email"], "role": "member"},
            headers=owner_csrf,
        )

        # Member cannot register global sources (Owner/Admin only).
        code_t1 = f"FRED_{uuid4().hex[:6].upper()}"
        code_t2 = f"AV_{uuid4().hex[:6].upper()}"
        live_app.state._test_created_source_codes.extend([code_t1, code_t2])  # type: ignore[attr-defined]

        mem_src = await member_client.post(
            "/api/v1/sources",
            json={
                "name": "Unauthorized Source",
                "provider_code": code_t1,
                "description": "Should fail RBAC",
                "source_type": "central_bank",
                "trust_tier": "tier_1",
            },
            headers=member_headers,
        )
        assert mem_src.status_code == 403

        # Owner registers Tier 1 and Tier 2 sources.
        src1 = await owner_client.post(
            "/api/v1/sources",
            json={
                "name": "Federal Reserve FRED",
                "provider_code": code_t1,
                "description": "Official Federal Reserve economic data",
                "source_type": "central_bank",
                "trust_tier": "tier_1",
                "is_official_provider": True,
                "licensing_notes": "Public domain / FRED terms",
            },
            headers=owner_headers,
        )
        src2 = await owner_client.post(
            "/api/v1/sources",
            json={
                "name": "Community Adapter Alpha",
                "provider_code": code_t2,
                "description": "Third-party adapter",
                "source_type": "community_adapter",
                "trust_tier": "tier_3",
                "is_official_provider": False,
            },
            headers=owner_headers,
        )
        assert src1.status_code == 201
        assert src2.status_code == 201
        src1_id = str(src1.json()["id"])
        src2_id = str(src2.json()["id"])

        # Filter sources by trust_tier.
        t1_list = await member_client.get(
            "/api/v1/sources?trust_tier=tier_1", headers=member_headers
        )
        assert t1_list.status_code == 200
        assert any(s["id"] == src1_id for s in t1_list.json()["items"])
        assert all(s["trust_tier"] == "tier_1" for s in t1_list.json()["items"])

        # Deactivating src2 prevents new evidence from referencing it.
        deact = await owner_client.patch(
            f"/api/v1/sources/{src2_id}",
            json={"is_active": False},
            headers=owner_headers,
        )
        assert deact.status_code == 200
        assert deact.json()["is_active"] is False

        inactive_ev = await member_client.post(
            "/api/v1/evidence",
            json={
                "source_id": src2_id,
                "evidence_type": "news_article",
                "entity_type": "other",
                "retrieval_timestamp": "2026-02-01T12:00:00Z",
            },
            headers=member_headers,
        )
        assert inactive_ev.status_code == 400
        assert inactive_ev.json()["error"]["code"] == "source_inactive"

        # Evidence cannot be pre-marked as validated at creation time.
        pre_validated = await member_client.post(
            "/api/v1/evidence",
            json={
                "source_id": src1_id,
                "evidence_type": "economic_observation",
                "entity_type": "economic_indicator",
                "retrieval_timestamp": "2026-02-01T12:00:00Z",
                "validation_status": "validated",
            },
            headers=member_headers,
        )
        assert pre_validated.status_code == 422

        # Create retrieved evidence with content_hash and excerpt; verify distinct dates.
        content_hash = "a" * 64
        ev_resp = await member_client.post(
            "/api/v1/evidence",
            json={
                "source_id": src1_id,
                "evidence_type": "regulatory_filing",
                "entity_type": "financial_statement",
                "title": "10-K Annual Report",
                "source_url": "https://www.sec.gov/Archives/edgar/data/example.htm",
                "publication_date": "2026-01-30",
                "retrieval_timestamp": "2026-02-01T08:30:00Z",
                "content_hash": content_hash,
                "excerpt": "Consolidated revenue increased 12% year-over-year.",
                "validation_status": "retrieved",
            },
            headers=member_headers,
        )
        assert ev_resp.status_code == 201
        ev_id = str(ev_resp.json()["id"])
        assert ev_resp.json()["validation_status"] == "retrieved"
        assert ev_resp.json()["publication_date"] == "2026-01-30"

        # Hash mismatch fails validation.
        bad_val = await member_client.post(
            f"/api/v1/evidence/{ev_id}/validate",
            json={"expected_content_hash": "b" * 64},
            headers=member_headers,
        )
        assert bad_val.status_code == 409

        # Matching hash promotes evidence to validated.
        good_val = await member_client.post(
            f"/api/v1/evidence/{ev_id}/validate",
            json={
                "expected_content_hash": content_hash,
                "validation_notes": "SHA-256 verified",
            },
            headers=member_headers,
        )
        assert good_val.status_code == 200
        assert good_val.json()["validation_status"] == "validated"

        # Ingestion metadata creation & retrieval (metadata only).
        ing_resp = await member_client.post(
            "/api/v1/ingestions",
            json={
                "source_id": src1_id,
                "data_type": "economic_indicators",
                "status": "completed",
                "records_processed": 12,
                "records_failed": 0,
            },
            headers=member_headers,
        )
        assert ing_resp.status_code == 201
        ing_id = str(ing_resp.json()["id"])

        ing_get = await member_client.get(f"/api/v1/ingestions/{ing_id}", headers=member_headers)
        assert ing_get.status_code == 200
        assert ing_get.json()["records_processed"] == 12
