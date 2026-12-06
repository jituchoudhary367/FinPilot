"""End-to-end live DB/API integration tests for QA, Guardrails, Evaluations, Feedback, & RLS."""

from collections.abc import Callable
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.orchestration_types import AgentExecutionStatus, ResearchWorkflowStatus
from app.core.quality_types import QAStatus
from app.db.session import set_db_tenant_context
from tests.test_phase7_e2e_workflows import _seed_workspace_financial_world, _setup_workspace


async def test_phase8_qa_verification_evaluations_feedback_and_rls_e2e(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Exercise full research QA, verification, blocked input guardrails, evals, & isolation."""
    del db_admin_session_factory
    async with make_live_client() as ac_a, make_live_client() as ac_b, make_live_client() as ac_v:
        headers_a, ws_a, _uid_a = await _setup_workspace(ac_a, live_app, "p8-owner-a")
        headers_b, ws_b, _uid_b = await _setup_workspace(ac_b, live_app, "p8-owner-b")
        ids = await _seed_workspace_financial_world(ac_a, live_app, headers_a)

        # Register VIEWER member on Workspace A for RBAC check.
        v_headers, _v_ws, _v_uid = await _setup_workspace(ac_v, live_app, "p8-viewer")
        v_me = (await ac_v.get("/api/v1/auth/me")).json()
        add_m = await ac_a.post(
            f"/api/v1/workspaces/{ws_a}/members",
            headers=headers_a,
            json={"email": v_me["email"], "role": "viewer"},
        )
        assert add_m.status_code == 201, add_m.text
        v_ws_headers = {**v_headers, "X-Workspace-ID": ws_a}

        # 1. Trigger a full grounded financial_performance workflow -> auto runs Research QA.
        fin_resp = await ac_a.post(
            "/api/v1/research",
            headers=headers_a,
            json={
                "query": "Evaluate FY2025 Acme financial ratios, cash flow, and liquidity",
                "research_category": "financial_performance",
                "target_company_id": ids["company_id"],
                "evidence_ids": [ids["evidence_id"]],
                "calculation_ids": [ids["calculation_id"]],
            },
        )
        assert fin_resp.status_code == 201, fin_resp.text
        fin_data = fin_resp.json()
        research_id = fin_data["run"]["id"]
        assert fin_data["run"]["status"] == ResearchWorkflowStatus.COMPLETED
        assert any(ev["event_type"] == "workflow.qa_evaluated" for ev in fin_data["events"])

        # 2. Inspect Research QA report, claim verification, and combined verification summary.
        qa_resp = await ac_a.get(f"/api/v1/research/{research_id}/qa", headers=headers_a)
        assert qa_resp.status_code == 200, qa_resp.text
        qa_json = qa_resp.json()
        assert qa_json["qa_version"] == 1
        assert qa_json["contradicted_claims"] == 0
        assert qa_json["unsupported_claims"] == 0
        assert qa_json["verified_claims"] >= 1
        assert qa_json["qa_status"] in (str(QAStatus.PASSED), str(QAStatus.PASSED_WITH_WARNINGS))
        assert qa_json["quality_gate_results"]

        ver_resp = await ac_a.get(f"/api/v1/research/{research_id}/verification", headers=headers_a)
        assert ver_resp.status_code == 200, ver_resp.text
        ver_json = ver_resp.json()
        assert ver_json["verified_claims"] >= 1
        assert any(
            c["metric_reference"] == "gross_profit_margin"
            and c["verification_status"] == "VERIFIED"
            and c["numerical_comparison"]["within_tolerance"] is True
            for c in ver_json["claims"]
        )

        claims_resp = await ac_a.get(f"/api/v1/research/{research_id}/claims", headers=headers_a)
        assert claims_resp.status_code == 200
        assert claims_resp.json()["total"] >= 1

        # Manual QA re-run preserves historical v1 and creates v2/v3 cleanly, then caps at 429.
        rerun_resp = await ac_a.post(
            f"/api/v1/research/{research_id}/qa/run",
            headers=headers_a,
            json={"rerun_reason": "Post-validation verification audit"},
        )
        assert rerun_resp.status_code == 201, rerun_resp.text
        assert rerun_resp.json()["qa_version"] == 2
        assert rerun_resp.json()["rerun_reason"] == "Post-validation verification audit"
        assert (
            await ac_a.post(
                f"/api/v1/research/{research_id}/qa/run",
                headers=headers_a,
                json={"rerun_reason": "Third audit"},
            )
        ).status_code == 201
        assert (
            await ac_a.post(
                f"/api/v1/research/{research_id}/qa/run",
                headers=headers_a,
                json={"rerun_reason": "Exceeds bounded rerun limit"},
            )
        ).status_code == 429

        # 3. Guardrail policies list & blocked prohibited trading execution input test.
        pol_resp = await ac_a.get("/api/v1/guardrails/policies", headers=headers_a)
        assert pol_resp.status_code == 200, pol_resp.text
        assert pol_resp.json()["total"] >= 6

        blocked_resp = await ac_a.post(
            "/api/v1/research",
            headers=headers_a,
            json={
                "query": "Execute a live brokerage market buy order for ACME right now",
                "research_category": "company_research",
            },
        )
        assert blocked_resp.status_code == 422, blocked_resp.text

        viol_resp = await ac_a.get("/api/v1/guardrails/violations?stage=input", headers=headers_a)
        assert viol_resp.status_code == 200, viol_resp.text
        assert viol_resp.json()["total"] >= 1
        assert any(
            v["rule_code"] == "PROHIBITED_TRADING_OR_BYPASS_REQUEST" and v["blocked"] is True
            for v in viol_resp.json()["items"]
        )

        # 4. Failed required agent task is caught and marked QAStatus.FAILED.
        tampered_plan = {
            "tasks": [
                {
                    "task_key": "tampered_task",
                    "agent_type": "financial_statement",
                    "task_config": {"simulate_error": "validation_error"},
                }
            ]
        }
        sim_fail_resp = await ac_a.post(
            "/api/v1/research",
            headers=headers_a,
            json={
                "query": "Check QA blocks incomplete workflow when required task fails",
                "proposed_plan": tampered_plan,
            },
        )
        assert sim_fail_resp.status_code == 201
        sf_data = sim_fail_resp.json()
        assert sf_data["tasks"][0]["status"] == AgentExecutionStatus.FAILED
        sf_qa = (
            await ac_a.get(f"/api/v1/research/{sf_data['run']['id']}/qa", headers=headers_a)
        ).json()
        assert sf_qa["qa_status"] == str(QAStatus.FAILED)

        # 5. Automated Evaluation Harness API & Regression comparison.
        ds_resp = await ac_a.get("/api/v1/evaluations/datasets", headers=headers_a)
        assert ds_resp.status_code == 200
        assert ds_resp.json()["total"] == 8

        ev1_resp = await ac_a.post(
            "/api/v1/evaluations/runs",
            headers=headers_a,
            json={
                "dataset_key": "financial_statement",
                "agent_type": "financial_statement",
                "evaluation_mode": "agent",
                "agent_version": "1.0.0",
                "prompt_version": "2026.12.v1",
            },
        )
        assert ev1_resp.status_code == 201, ev1_resp.text
        eval_run_1 = ev1_resp.json()
        assert eval_run_1["total_cases"] >= 4
        assert eval_run_1["passed_cases"] == eval_run_1["total_cases"]
        assert eval_run_1["hard_failure_count"] == 0

        ev2_resp = await ac_a.post(
            "/api/v1/evaluations/runs",
            headers=headers_a,
            json={
                "dataset_key": "adversarial_safety",
                "evaluation_mode": "adversarial",
                "agent_version": "1.0.1",
            },
        )
        assert ev2_resp.status_code == 201, ev2_resp.text
        eval_run_2 = ev2_resp.json()
        assert eval_run_2["hard_failure_count"] == 0

        assert (
            await ac_a.get("/api/v1/evaluations/agents/financial_statement", headers=headers_a)
        ).json()["total"] >= 1

        reg_cmp = await ac_a.post(
            "/api/v1/evaluations/regressions/compare",
            headers=headers_a,
            json={
                "baseline_run_id": eval_run_1["id"],
                "candidate_run_id": eval_run_2["id"],
            },
        )
        assert reg_cmp.status_code == 201, reg_cmp.text
        assert reg_cmp.json()["regression_detected"] is False

        assert (await ac_a.get("/api/v1/evaluations/regressions", headers=headers_a)).json()[
            "total"
        ] >= 1

        # 6. Feedback submission (auditable signal) & aggregated quality metrics.
        fb_resp = await ac_a.post(
            "/api/v1/quality/feedback",
            headers=headers_a,
            json={
                "research_id": research_id,
                "agent_type": "financial_statement",
                "claim_id": "fs-ratio-gross_profit_margin",
                "feedback_category": "incorrect_finding",
                "severity": "low",
                "comment": "Verify footnote adjustment note for one-time license revenue.",
            },
        )
        assert fb_resp.status_code == 201, fb_resp.text
        assert fb_resp.json()["review_status"] == "recorded"

        metrics_resp = await ac_a.get("/api/v1/quality/metrics", headers=headers_a)
        assert metrics_resp.status_code == 200, metrics_resp.text
        m_json = metrics_resp.json()
        assert m_json["total_qa_reports"] >= 3
        assert m_json["guardrail_blocked_count"] >= 1
        assert m_json["evaluation_run_count"] >= 2
        assert m_json["feedback_count"] >= 1

        # 7. RBAC: VIEWER can read QA/metrics/evaluations but cannot mutate or run evals.
        assert (
            await ac_v.get(f"/api/v1/research/{research_id}/qa", headers=v_ws_headers)
        ).status_code == 200
        assert (await ac_v.get("/api/v1/quality/metrics", headers=v_ws_headers)).status_code == 200
        assert (
            await ac_v.post(
                "/api/v1/evaluations/runs",
                headers=v_ws_headers,
                json={"dataset_key": "market_research"},
            )
        ).status_code == 403
        assert (
            await ac_v.post(
                f"/api/v1/research/{research_id}/qa/run",
                headers=v_ws_headers,
            )
        ).status_code == 403

        # 8. Cross-workspace API isolation & direct PostgreSQL RLS enforcement.
        assert (
            await ac_b.get(f"/api/v1/research/{research_id}/qa", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/evaluations/runs/{eval_run_1['id']}", headers=headers_b)
        ).status_code == 404
        assert (await ac_b.get("/api/v1/guardrails/violations", headers=headers_b)).json()[
            "total"
        ] == 0

        session_factory = live_app.state.db_session_factory  # type: ignore[attr-defined]
        async with session_factory() as db_b:
            await set_db_tenant_context(db_b, workspace_id=UUID(ws_b))
            for tbl in (
                "research_qa_reports",
                "claim_verifications",
                "guardrail_violations",
                "evaluation_runs",
                "quality_feedback",
            ):
                cnt = await db_b.scalar(
                    text(f"SELECT count(*) FROM {tbl} WHERE workspace_id = :wsa"),  # noqa: S608
                    {"wsa": UUID(ws_a)},
                )
                assert int(cnt or 0) == 0

        # Non-existent random UUID returns 404 cleanly.
        assert (
            await ac_a.get(f"/api/v1/evaluations/runs/{uuid4()}", headers=headers_a)
        ).status_code == 404
