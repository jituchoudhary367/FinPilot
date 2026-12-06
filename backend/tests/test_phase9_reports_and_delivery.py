"""End-to-end & unit verification for Research Reports, Exports, Sharing, Feedback, & RLS."""

from collections.abc import Callable
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.orchestration_types import ResearchWorkflowStatus
from app.core.quality_types import QAStatus
from app.db.session import set_db_tenant_context
from app.reports.exporter import _csv_safe_cell
from tests.test_phase7_e2e_workflows import _seed_workspace_financial_world, _setup_workspace


def test_csv_formula_injection_mitigation() -> None:
    """Verify dangerous spreadsheet leading prefixes are neutralized safely."""
    assert _csv_safe_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert _csv_safe_cell("+1+1") == "'+1+1"
    assert _csv_safe_cell("-cmd") == "'-cmd"
    assert _csv_safe_cell("@sys") == "'@sys"
    assert _csv_safe_cell("\t=1+2") == "'\t=1+2"
    assert _csv_safe_cell("Safe Value 12.5") == "Safe Value 12.5"
    assert _csv_safe_cell(None) == ""


async def test_phase9_reports_exports_sharing_iteration_and_isolation_e2e(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Exercise full research listing, status polling, reports, exports, sharing, & RLS."""
    async with (
        make_live_client() as ac_a,
        make_live_client() as ac_b,
        make_live_client() as ac_m,
        make_live_client() as ac_v,
    ):
        headers_a, ws_a, uid_a = await _setup_workspace(ac_a, live_app, "p9-owner-a")
        headers_b, ws_b, uid_b = await _setup_workspace(ac_b, live_app, "p9-owner-b")
        ids = await _seed_workspace_financial_world(ac_a, live_app, headers_a)

        # Add a Member and a Viewer to Workspace A for sharing and RBAC checks.
        _m_h, _m_ws, uid_m = await _setup_workspace(ac_m, live_app, "p9-member")
        m_email = (await ac_m.get("/api/v1/auth/me")).json()["email"]
        add_m = await ac_a.post(
            f"/api/v1/workspaces/{ws_a}/members",
            headers=headers_a,
            json={"email": m_email, "role": "member"},
        )
        assert add_m.status_code == 201, add_m.text

        v_headers, _v_ws, _uid_v = await _setup_workspace(ac_v, live_app, "p9-viewer")
        v_email = (await ac_v.get("/api/v1/auth/me")).json()["email"]
        add_v = await ac_a.post(
            f"/api/v1/workspaces/{ws_a}/members",
            headers=headers_a,
            json={"email": v_email, "role": "viewer"},
        )
        assert add_v.status_code == 201, add_v.text
        v_ws_headers = {**v_headers, "X-Workspace-ID": ws_a}
        m_ws_headers = {**_m_h, "X-Workspace-ID": ws_a}

        # 1. Create a grounded investment_analysis run with portfolio + evidence + calculations.
        run_resp = await ac_a.post(
            "/api/v1/research",
            headers=headers_a,
            json={
                "title": "Acme Technologies FY2025 Investment Memo",
                "query": (
                    "Comprehensive FY2025 research on Acme financials, "
                    "market, risk, and portfolio fit"
                ),
                "research_category": "comprehensive_investment_research",
                "target_company_id": ids["company_id"],
                "target_portfolio_id": ids["portfolio_id"],
                "tickers": ["ACME"],
                "evidence_ids": [ids["evidence_id"]],
                "calculation_ids": [ids["calculation_id"]],
            },
        )
        assert run_resp.status_code == 201, run_resp.text
        run_data = run_resp.json()
        run_id = run_data["run"]["id"]
        assert run_data["run"]["status"] == ResearchWorkflowStatus.COMPLETED

        # 2. Verify research listing filters, rename/archive, and lightweight status endpoint.
        list_resp = await ac_a.get(
            "/api/v1/research",
            headers=headers_a,
            params={"search": "Investment Memo"},
        )
        assert list_resp.status_code == 200, list_resp.text
        list_json = list_resp.json()
        assert list_json["total"] == 1
        assert list_json["items"][0]["title"] == "Acme Technologies FY2025 Investment Memo"
        assert list_json["items"][0]["qa_status"] in (
            str(QAStatus.PASSED),
            str(QAStatus.PASSED_WITH_WARNINGS),
        )

        patch_resp = await ac_a.patch(
            f"/api/v1/research/{run_id}",
            headers=headers_a,
            json={"title": "Acme FY2025 Memo (Updated)"},
        )
        assert patch_resp.status_code == 200, patch_resp.text
        assert patch_resp.json()["title"] == "Acme FY2025 Memo (Updated)"

        status_resp = await ac_a.get(f"/api/v1/research/{run_id}/status", headers=headers_a)
        assert status_resp.status_code == 200, status_resp.text
        status_json = status_resp.json()
        assert status_json["is_terminal"] is True
        assert status_json["total_steps"] >= 5
        assert status_json["completed_steps"] >= 5

        # 3. Generate a structured versioned Research Report idempotently & inspect all 13 sections.
        idem_key = f"rep-{uuid4().hex[:10]}"
        gen1 = await ac_a.post(
            "/api/v1/reports/generate",
            headers=headers_a,
            json={"research_id": run_id, "idempotency_key": idem_key},
        )
        assert gen1.status_code == 201, gen1.text
        rep1 = gen1.json()
        report_id = rep1["id"]
        assert rep1["latest_version"] == 1
        assert rep1["is_approved_for_export"] is True
        assert rep1["active_version"]["generation_mode"] == "standard"
        doc = rep1["document"]
        assert doc["cover"]["title"] == "Acme FY2025 Memo (Updated)"
        assert doc["executive_summary"]["non_advisory_notice"]
        assert doc["company_overview"]["available"] is True
        assert doc["key_findings"]
        assert doc["sources_and_evidence"]

        # Same idempotency key returns identical report version 1 without creating v2.
        gen1_repeat = await ac_a.post(
            "/api/v1/reports/generate",
            headers=headers_a,
            json={"research_id": run_id, "idempotency_key": idem_key},
        )
        assert gen1_repeat.status_code == 201
        assert gen1_repeat.json()["latest_version"] == 1

        # Forced regeneration creates immutable v2 while preserving v1.
        gen2 = await ac_a.post(
            "/api/v1/reports/generate",
            headers=headers_a,
            json={"research_id": run_id, "force_new_version": True},
        )
        assert gen2.status_code == 201, gen2.text
        assert gen2.json()["latest_version"] == 2

        vers_resp = await ac_a.get(f"/api/v1/reports/{report_id}/versions", headers=headers_a)
        assert vers_resp.status_code == 200
        assert [v["version_number"] for v in vers_resp.json()["items"]] == [2, 1]

        v1_detail = await ac_a.get(
            f"/api/v1/reports/{report_id}",
            headers=headers_a,
            params={"version": 1},
        )
        assert v1_detail.status_code == 200
        assert v1_detail.json()["active_version"]["version_number"] == 1

        # Viewer RBAC: allowed to read reports/findings, forbidden to generate/export/share.
        assert (
            await ac_v.get(f"/api/v1/reports/{report_id}", headers=v_ws_headers)
        ).status_code == 200
        assert (
            await ac_v.post(
                "/api/v1/reports/generate",
                headers=v_ws_headers,
                json={"research_id": run_id},
            )
        ).status_code == 403

        # 4. Inspect Finding and linked Evidence / Calculations.
        findings_resp = await ac_a.get(f"/api/v1/reports/{report_id}/findings", headers=headers_a)
        assert findings_resp.status_code == 200
        findings_items = findings_resp.json()["items"]
        assert findings_items
        finding_id = findings_items[0]["finding_id"]

        f_ev = await ac_a.get(f"/api/v1/findings/{finding_id}/evidence", headers=headers_a)
        assert f_ev.status_code == 200, f_ev.text
        assert f_ev.json()["finding"]["finding_id"] == finding_id

        r_qa = await ac_a.get(f"/api/v1/reports/{report_id}/qa", headers=headers_a)
        assert r_qa.status_code == 200
        assert r_qa.json()["research_id"] == run_id

        # 5. Export PDF, Markdown, and CSV datasets and verify export audit history.
        pdf_exp = await ac_a.post(
            f"/api/v1/reports/{report_id}/export",
            headers=headers_a,
            json={"export_format": "pdf"},
        )
        assert pdf_exp.status_code == 200, pdf_exp.text
        assert pdf_exp.content.startswith(b"%PDF-")
        assert pdf_exp.headers["x-export-checksum-sha256"]

        md_exp = await ac_a.post(
            f"/api/v1/reports/{report_id}/export",
            headers=headers_a,
            json={"export_format": "markdown"},
        )
        assert md_exp.status_code == 200, md_exp.text
        assert "Executive Summary" in md_exp.text
        assert "Sources & Evidence Appendix" in md_exp.text

        for ds_key in ("financial_metrics", "risk_register", "findings", "portfolio_holdings"):
            csv_exp = await ac_a.post(
                f"/api/v1/reports/{report_id}/export",
                headers=headers_a,
                json={"export_format": "csv", "dataset_key": ds_key},
            )
            assert csv_exp.status_code == 200, csv_exp.text
            assert "text/csv" in csv_exp.headers["content-type"]

        # Viewer denied export.
        assert (
            await ac_v.post(
                f"/api/v1/reports/{report_id}/export",
                headers=v_ws_headers,
                json={"export_format": "markdown"},
            )
        ).status_code == 403

        exports_list = await ac_a.get(f"/api/v1/reports/{report_id}/exports", headers=headers_a)
        assert exports_list.status_code == 200
        assert exports_list.json()["total"] == 6

        # 6. Share with Workspace A Member, reject external user, revoke share.
        share_ok = await ac_a.post(
            f"/api/v1/reports/{report_id}/share",
            headers=headers_a,
            json={
                "shared_with_user_id": uid_m,
                "access_level": "comment",
                "note": "Please verify risk register thresholds.",
            },
        )
        assert share_ok.status_code == 201, share_ok.text
        share_id = share_ok.json()["id"]

        # Member can read shared report.
        assert (
            await ac_m.get(f"/api/v1/reports/{report_id}", headers=m_ws_headers)
        ).status_code == 200

        # Sharing outside Workspace A (Owner B) must be denied.
        share_bad = await ac_a.post(
            f"/api/v1/reports/{report_id}/share",
            headers=headers_a,
            json={"shared_with_user_id": uid_b, "access_level": "view"},
        )
        assert share_bad.status_code == 403, share_bad.text

        shares_list = await ac_a.get(f"/api/v1/reports/{report_id}/shares", headers=headers_a)
        assert shares_list.status_code == 200
        assert shares_list.json()["total"] == 1

        revoke_resp = await ac_a.delete(
            f"/api/v1/reports/{report_id}/share/{share_id}", headers=headers_a
        )
        assert revoke_resp.status_code == 200
        assert revoke_resp.json()["is_revoked"] is True

        # 7. Submit feedback linked to both research_id and report_id.
        fb_resp = await ac_a.post(
            "/api/v1/feedback",
            headers=headers_a,
            json={
                "research_id": run_id,
                "report_id": report_id,
                "feedback_category": "missing_research_area",
                "severity": "medium",
                "comment": "Include peer cloud gross margin dispersion in next iteration.",
            },
        )
        assert fb_resp.status_code == 201, fb_resp.text
        assert fb_resp.json()["report_id"] == report_id

        fb_list = await ac_a.get(f"/api/v1/research/{run_id}/feedback", headers=headers_a)
        assert fb_list.status_code == 200
        assert fb_list.json()["total"] == 1

        # 8. Rerun research iteration preserving parent_run_id & archiving check.
        rerun_resp = await ac_a.post(
            f"/api/v1/research/{run_id}/rerun",
            headers=headers_a,
            json={
                "title": "Acme FY2025 Memo (Iteration 2)",
                "reason": "Add peer gross margin comparison note",
            },
        )
        assert rerun_resp.status_code == 201, rerun_resp.text
        rerun_id = rerun_resp.json()["run"]["id"]
        assert rerun_resp.json()["run"]["parent_run_id"] == run_id

        # Archive parent run; verify default listing excludes archived runs.
        arch_resp = await ac_a.patch(
            f"/api/v1/research/{run_id}",
            headers=headers_a,
            json={"is_archived": True},
        )
        assert arch_resp.status_code == 200
        assert arch_resp.json()["is_archived"] is True

        active_runs = (await ac_a.get("/api/v1/research", headers=headers_a)).json()["items"]
        assert all(r["id"] != run_id for r in active_runs)
        all_runs = (
            await ac_a.get(
                "/api/v1/research", headers=headers_a, params={"include_archived": "true"}
            )
        ).json()["items"]
        assert any(r["id"] == run_id for r in all_runs)

        # 9. Failed QA diagnostic draft behavior via synthetic contradicted claim check.
        async with db_admin_session_factory() as admin_db:
            qa_row_id = rep1["qa_report_id"]
            await admin_db.execute(
                text(
                    "UPDATE research_qa_reports SET qa_status = 'failed', "
                    "contradicted_claims = 1 WHERE id = :qid"
                ),
                {"qid": UUID(qa_row_id)},
            )
            await admin_db.commit()

        diag_rep = await ac_a.post(
            "/api/v1/reports/generate",
            headers=headers_a,
            json={"research_id": rerun_id},
        )
        assert diag_rep.status_code == 201, diag_rep.text
        diag_id = diag_rep.json()["id"]
        # Re-generate on the run whose QA row was marked FAILED:
        failed_diag = await ac_a.post(
            "/api/v1/reports/generate",
            headers=headers_a,
            json={"research_id": run_id, "force_new_version": True},
        )
        assert failed_diag.status_code == 201, failed_diag.text
        failed_json = failed_diag.json()
        assert failed_json["is_approved_for_export"] is False
        assert failed_json["active_version"]["generation_mode"] == "diagnostic_draft"

        blocked_exp = await ac_a.post(
            f"/api/v1/reports/{failed_json['id']}/export",
            headers=headers_a,
            json={"export_format": "markdown"},
        )
        assert blocked_exp.status_code == 422, blocked_exp.text
        assert blocked_exp.json()["error"]["code"] == "report_qa_failed_export_blocked"

        allowed_diag_exp = await ac_a.post(
            f"/api/v1/reports/{failed_json['id']}/export",
            headers=headers_a,
            json={"export_format": "markdown", "allow_failed_diagnostic": True},
        )
        assert allowed_diag_exp.status_code == 200, allowed_diag_exp.text
        assert "DIAGNOSTIC DRAFT" in allowed_diag_exp.text
        del diag_id

        # 10. Cross-workspace API isolation (404) & PostgreSQL RLS on Phase 9 tables.
        assert (
            await ac_b.get(f"/api/v1/reports/{report_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/reports/{report_id}/exports", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/findings/{finding_id}/evidence", headers=headers_b)
        ).status_code == 404

        app_session_factory = live_app.state.db_session_factory  # type: ignore[attr-defined]
        async with app_session_factory() as rls_db:
            await set_db_tenant_context(rls_db, workspace_id=UUID(ws_b), user_id=UUID(uid_b))
            queries = [
                (
                    "research_reports",
                    text("SELECT count(*) FROM research_reports WHERE workspace_id = :wsa"),
                ),
                (
                    "research_report_versions",
                    text("SELECT count(*) FROM research_report_versions WHERE workspace_id = :wsa"),
                ),
                (
                    "report_exports",
                    text("SELECT count(*) FROM report_exports WHERE workspace_id = :wsa"),
                ),
                (
                    "report_shares",
                    text("SELECT count(*) FROM report_shares WHERE workspace_id = :wsa"),
                ),
            ]
            for tbl, stmt in queries:
                count = (await rls_db.execute(stmt, {"wsa": UUID(ws_a)})).scalar_one()
                assert count == 0, f"RLS leak detected in {tbl}"

        del uid_a
