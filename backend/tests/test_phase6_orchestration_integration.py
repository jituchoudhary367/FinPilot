"""Phase 6 integration tests: API endpoints, DAG waves, retries,
cancellation, checkpoints, and Celery recovery.
"""

from collections.abc import Callable
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select

from app.core.orchestration_types import (
    AgentExecutionStatus,
    ResearchWorkflowStatus,
)
from app.db.session import set_db_tenant_context
from app.models.orchestration import WorkflowTask
from app.workers.tasks import execute_workflow_async, execute_workflow_task
from tests.conftest import register_and_get_headers


async def _setup_workspace(
    ac: AsyncClient,
    live_app: object,
    prefix: str,
) -> tuple[dict[str, str], str]:
    user_data, csrf_headers = await register_and_get_headers(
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
    return headers, workspace_id


async def test_agents_registry_endpoints_and_rbac(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    async with make_live_client() as ac:
        headers, workspace_id = await _setup_workspace(ac, live_app, "p6-agents")

        list_resp = await ac.get("/api/v1/agents", headers=headers)
        assert list_resp.status_code == 200, list_resp.text
        agent_types = {item["agent_type"] for item in list_resp.json()["items"]}
        assert {
            "market_research",
            "financial_statement",
            "risk_analysis",
            "portfolio_analysis",
            "economic_research",
            "investment_committee",
        }.issubset(agent_types)

        create_resp = await ac.post(
            "/api/v1/agents",
            headers=headers,
            json={
                "agent_name": "Custom Risk Agent Preview",
                "agent_type": "risk_analysis",
                "version": "9.1.0",
                "description": "Test versioned risk agent registration",
                "capabilities": ["stress_test"],
                "allowed_tool_names": ["fetch_market_quote"],
            },
        )
        assert create_resp.status_code == 201, create_resp.text
        assert create_resp.json()["version"] == "9.1.0"

        # Register VIEWER member on a separate client so owner cookies stay intact.
        async with make_live_client() as viewer_ac:
            viewer_user, _viewer_csrf = await register_and_get_headers(
                viewer_ac, live_app, full_name="Viewer Member", email_prefix="p6-viewer"
            )
            add_member = await ac.post(
                f"/api/v1/workspaces/{workspace_id}/members",
                headers=headers,
                json={"email": viewer_user["user"]["email"], "role": "viewer"},
            )
            assert add_member.status_code == 201, add_member.text

            login_resp = await viewer_ac.post(
                "/api/v1/auth/login",
                json={"email": viewer_user["user"]["email"], "password": "StrongPass123!"},
            )
            assert login_resp.status_code == 200
            csrf = login_resp.cookies.get("finpilot_csrf") or login_resp.json()["csrf_token"]
            v_headers = {"X-CSRF-Token": csrf, "X-Workspace-ID": workspace_id}

            v_list = await viewer_ac.get("/api/v1/agents", headers=v_headers)
            assert v_list.status_code == 200
            v_post = await viewer_ac.post(
                "/api/v1/agents",
                headers=v_headers,
                json={
                    "agent_name": "Unauthorized",
                    "agent_type": "risk_analysis",
                    "version": "9.2.0",
                    "description": "Should be forbidden",
                },
            )
            assert v_post.status_code == 403


async def test_comprehensive_research_run_dag_events_and_idempotency(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    async with make_live_client() as ac:
        headers, _workspace_id = await _setup_workspace(ac, live_app, "p6-comp")
        idem = "idem-comprehensive-run-001"
        resp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Comprehensive investment committee research on NVDA",
                "tickers": ["NVDA"],
                "idempotency_key": idem,
            },
        )
        assert resp.status_code == 201, resp.text
        detail = resp.json()
        run_id = detail["run"]["id"]
        assert detail["run"]["status"] == ResearchWorkflowStatus.COMPLETED
        assert detail["run"]["research_category"] == "comprehensive_investment_research"
        assert "investment_committee" in detail["plan"]["selected_agents"]
        assert detail["execution"]["completed_steps"] >= 4
        assert detail["execution"]["failed_steps"] == 0
        assert len(detail["checkpoints"]) >= 3
        assert len(detail["events"]) >= 6

        # Replaying with exact same idempotency_key returns existing run without duplicating tasks.
        replay_resp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Comprehensive investment committee research on NVDA",
                "idempotency_key": idem,
            },
        )
        assert replay_resp.status_code == 201
        assert replay_resp.json()["run"]["id"] == run_id

        # Inspect /graph, /events, /research list, and /executions endpoints.
        graph_resp = await ac.get(f"/api/v1/research/{run_id}/graph", headers=headers)
        assert graph_resp.status_code == 200, graph_resp.text
        batches = graph_resp.json()["execution_batches"]
        assert "risk_analysis" not in batches[0]
        assert "investment_committee" in batches[-1]

        events_resp = await ac.get(f"/api/v1/research/{run_id}/events", headers=headers)
        assert events_resp.status_code == 200
        assert events_resp.json()["total"] >= 6

        list_resp = await ac.get("/api/v1/research", headers=headers)
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] == 1

        execs_resp = await ac.get(f"/api/v1/executions?run_id={run_id}", headers=headers)
        assert execs_resp.status_code == 200
        assert execs_resp.json()["total"] >= 4
        first_exec_id = execs_resp.json()["items"][0]["id"]
        one_exec = await ac.get(f"/api/v1/executions/{first_exec_id}", headers=headers)
        assert one_exec.status_code == 200


async def test_retryable_recovery_nonretryable_block_and_optional_partial_completion(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    async with make_live_client() as ac:
        headers, _ = await _setup_workspace(ac, live_app, "p6-retry")

        # 1. Retryable transient error on attempt 1 recovers on attempt 2.
        retry_resp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Evaluate AAPL risk factors",
                "research_category": "risk_analysis",
                "parameters": {
                    "task_directives": {
                        "market_research": {
                            "simulate_error": "provider_unavailable",
                            "fail_on_attempts": [1],
                        }
                    }
                },
            },
        )
        assert retry_resp.status_code == 201, retry_resp.text
        rdata = retry_resp.json()
        assert rdata["run"]["status"] == ResearchWorkflowStatus.COMPLETED
        mr_attempts = [e for e in rdata["agent_executions"] if e["agent_type"] == "market_research"]
        assert len(mr_attempts) == 2
        assert mr_attempts[0]["status"] == AgentExecutionStatus.FAILED
        assert mr_attempts[0]["retry_scheduled"] is True
        assert mr_attempts[1]["status"] == AgentExecutionStatus.SUCCEEDED

        # 2. Non-retryable required failure blocks downstream RiskAnalysisAgent and fails workflow.
        nonretry_resp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Evaluate AAPL risk factors with validation error",
                "research_category": "risk_analysis",
                "parameters": {
                    "task_directives": {
                        "market_research": {
                            "simulate_error": "validation_error",
                        }
                    }
                },
            },
        )
        assert nonretry_resp.status_code == 201, nonretry_resp.text
        ndata = nonretry_resp.json()
        assert ndata["run"]["status"] == ResearchWorkflowStatus.FAILED
        task_statuses = {t["task_key"]: t["status"] for t in ndata["tasks"]}
        assert task_statuses["market_research"] == AgentExecutionStatus.FAILED
        assert task_statuses["risk_analysis"] == AgentExecutionStatus.BLOCKED

        # 3. Optional task failure results in PARTIALLY_COMPLETED workflow cleanly.
        partial_resp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Analyze MSFT company overview",
                "research_category": "company_research",
                "parameters": {
                    "task_directives": {
                        "economic_research": {
                            "simulate_error": "validation_error",
                        }
                    }
                },
            },
        )
        assert partial_resp.status_code == 201, partial_resp.text
        pdata = partial_resp.json()
        assert pdata["run"]["status"] == ResearchWorkflowStatus.PARTIALLY_COMPLETED


async def test_cancellation_and_budget_enforcement(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    async with make_live_client() as ac:
        headers, _ = await _setup_workspace(ac, live_app, "p6-cancel")

        # Enqueue without executing immediately, then cancel.
        queued_resp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Macro inflation study",
                "research_category": "macroeconomic_research",
                "execute_immediately": False,
            },
        )
        assert queued_resp.status_code == 201, queued_resp.text
        run_id = queued_resp.json()["run"]["id"]
        assert queued_resp.json()["run"]["status"] == ResearchWorkflowStatus.QUEUED

        cancel_resp = await ac.post(
            f"/api/v1/research/{run_id}/cancel",
            headers=headers,
            json={"reason": "No longer needed"},
        )
        assert cancel_resp.status_code == 200, cancel_resp.text
        assert cancel_resp.json()["run"]["status"] == ResearchWorkflowStatus.CANCELLED
        assert all(
            t["status"] == AgentExecutionStatus.CANCELLED for t in cancel_resp.json()["tasks"]
        )

        # Cancelling already terminal run returns 409 Conflict.
        cancel_again = await ac.post(f"/api/v1/research/{run_id}/cancel", headers=headers)
        assert cancel_again.status_code == 409

        # Reject plan exceeding budget.max_steps with 400.
        budget_resp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Comprehensive investment check exceeding 1-step budget",
                "research_category": "comprehensive_investment_research",
                "budget": {
                    "max_steps": 1,
                    "max_duration_seconds": 60.0,
                    "max_cost_usd": 1.0,
                    "max_concurrency": 2,
                },
            },
        )
        assert budget_resp.status_code == 400


async def test_celery_worker_recovery_and_duplicate_delivery_idempotency(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Verify interrupted RUNNING tasks recover via Celery worker helper cleanly."""
    async with make_live_client() as ac:
        headers, workspace_id = await _setup_workspace(ac, live_app, "p6-celery")
        queued_resp = await ac.post(
            "/api/v1/research",
            headers=headers,
            json={
                "query": "Analyze Tesla risk posture via Celery worker recovery",
                "research_category": "risk_analysis",
                "execute_immediately": False,
            },
        )
        assert queued_resp.status_code == 201
        detail = queued_resp.json()
        run_id = detail["run"]["id"]
        execution_id = detail["execution"]["id"]
        created_by = detail["run"]["created_by"]

        # Simulate a worker crash leaving one root task stuck in RUNNING state.
        session_factory = live_app.state.db_session_factory  # type: ignore[attr-defined]
        async with session_factory() as db:
            await set_db_tenant_context(
                db, user_id=UUID(created_by), workspace_id=UUID(workspace_id)
            )
            stale = await db.scalar(
                select(WorkflowTask).where(
                    WorkflowTask.workspace_id == UUID(workspace_id),
                    WorkflowTask.execution_id == UUID(execution_id),
                    WorkflowTask.task_key == "market_research",
                )
            )
            assert stale is not None
            stale.status = str(AgentExecutionStatus.RUNNING)
            await db.commit()

        # Execute recovery + completion via the Celery worker coroutine.
        worker_out = await execute_workflow_async(
            workspace_id=UUID(workspace_id),
            run_id=UUID(run_id),
            execution_id=UUID(execution_id),
            actor_user_id=UUID(created_by),
            settings=live_app.state.settings,  # type: ignore[attr-defined]
        )
        assert worker_out["status"] == ResearchWorkflowStatus.COMPLETED

        # Duplicate Celery task delivery on already-completed execution -> idempotent no-op.
        dup_out = await execute_workflow_async(
            workspace_id=UUID(workspace_id),
            run_id=UUID(run_id),
            execution_id=UUID(execution_id),
            actor_user_id=UUID(created_by),
            settings=live_app.state.settings,  # type: ignore[attr-defined]
        )
        assert dup_out.get("idempotent_noop") is True
        assert dup_out["status"] == ResearchWorkflowStatus.COMPLETED
        assert execute_workflow_task.name == "finpilot.orchestrator.execute_workflow"
