"""Tests for FastAPI application initialization, middleware, and error handling."""

import pytest
from fastapi import status
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.errors import AppException
from app.main import create_app


def test_app_registers_only_foundational_endpoints(test_settings: Settings) -> None:
    """Only Phase 1, Phase 2, and Phase 3 data-layer routes are mounted on the API."""
    app = create_app(test_settings)
    paths = set(app.openapi()["paths"].keys())

    assert paths == {
        "/health",
        "/health/live",
        "/health/ready",
        "/health/dependencies",
        "/ready",
        "/metrics",
        "/api/v1/health",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
        "/api/v1/auth/change-password",
        "/api/v1/workspaces",
        "/api/v1/workspaces/{workspace_id}",
        "/api/v1/workspaces/{workspace_id}/members",
        "/api/v1/workspaces/{workspace_id}/members/{user_id}",
        "/api/v1/workspaces/{workspace_id}/transfer-ownership",
        "/api/v1/companies",
        "/api/v1/companies/{company_id}",
        "/api/v1/securities",
        "/api/v1/securities/{security_id}",
        "/api/v1/financial-statements",
        "/api/v1/financial-statements/{statement_id}",
        "/api/v1/financial-metrics",
        "/api/v1/market-data",
        "/api/v1/economic-indicators",
        "/api/v1/portfolios",
        "/api/v1/portfolios/{portfolio_id}",
        "/api/v1/portfolios/{portfolio_id}/holdings",
        "/api/v1/sources",
        "/api/v1/sources/{source_id}",
        "/api/v1/evidence",
        "/api/v1/evidence/{evidence_id}",
        "/api/v1/evidence/{evidence_id}/validate",
        "/api/v1/ingestions",
        "/api/v1/ingestions/{ingestion_id}",
        "/api/v1/mcp/servers",
        "/api/v1/mcp/servers/{server_id}",
        "/api/v1/mcp/servers/{server_id}/connect",
        "/api/v1/mcp/servers/{server_id}/disconnect",
        "/api/v1/mcp/servers/{server_id}/health",
        "/api/v1/mcp/servers/{server_id}/discover",
        "/api/v1/mcp/tools",
        "/api/v1/mcp/tools/{tool_id}",
        "/api/v1/mcp/tools/{tool_id}/approve",
        "/api/v1/mcp/tools/{tool_id}/disable",
        "/api/v1/mcp/permissions",
        "/api/v1/mcp/permissions/{permission_id}",
        "/api/v1/mcp/credentials",
        "/api/v1/mcp/credentials/{credential_id}/rotate",
        "/api/v1/mcp/credentials/{credential_id}/revoke",
        "/api/v1/mcp/execute",
        "/api/v1/mcp/executions",
        "/api/v1/mcp/executions/{execution_id}",
        "/api/v1/mcp/telemetry",
        "/api/v1/data-processing/runs",
        "/api/v1/data-processing/runs/{run_id}",
        "/api/v1/data-processing/runs/{run_id}/stages",
        "/api/v1/raw-data",
        "/api/v1/raw-data/{raw_record_id}",
        "/api/v1/validation/results",
        "/api/v1/validation/results/{validation_id}",
        "/api/v1/reconciliation/conflicts",
        "/api/v1/reconciliation/{reconciliation_id}",
        "/api/v1/calculations",
        "/api/v1/calculations/{calculation_id}",
        "/api/v1/provenance/{entity_type}/{entity_id}",
        "/api/v1/research",
        "/api/v1/research/{run_id}",
        "/api/v1/research/{run_id}/cancel",
        "/api/v1/research/{run_id}/graph",
        "/api/v1/research/{run_id}/events",
        "/api/v1/agents",
        "/api/v1/executions",
        "/api/v1/executions/{execution_id}",
        "/api/v1/executions/{execution_id}/llm",
        "/api/v1/evaluations/runs",
        "/api/v1/evaluations/runs/{run_id}",
        "/api/v1/evaluations/datasets",
        "/api/v1/evaluations/agents/{agent_id}",
        "/api/v1/evaluations/regressions",
        "/api/v1/evaluations/regressions/compare",
        "/api/v1/research/{research_id}/qa",
        "/api/v1/research/{research_id}/qa/run",
        "/api/v1/research/{research_id}/claims",
        "/api/v1/research/{research_id}/verification",
        "/api/v1/guardrails/policies",
        "/api/v1/guardrails/violations",
        "/api/v1/quality/metrics",
        "/api/v1/quality/feedback",
        "/api/v1/feedback",
        "/api/v1/research/{run_id}/status",
        "/api/v1/research/{run_id}/rerun",
        "/api/v1/research/{research_id}/feedback",
        "/api/v1/reports/generate",
        "/api/v1/reports",
        "/api/v1/reports/{report_id}",
        "/api/v1/reports/{report_id}/versions",
        "/api/v1/reports/{report_id}/export",
        "/api/v1/reports/{report_id}/exports",
        "/api/v1/reports/{report_id}/share",
        "/api/v1/reports/{report_id}/shares",
        "/api/v1/reports/{report_id}/share/{share_id}",
        "/api/v1/reports/{report_id}/findings",
        "/api/v1/reports/{report_id}/qa",
        "/api/v1/findings/{finding_id}",
        "/api/v1/findings/{finding_id}/evidence",
        "/api/v1/operations/usage",
    }


async def test_request_id_propagation_and_generation(client: AsyncClient) -> None:
    """Incoming X-Request-ID is echoed; missing header generates a new UUID."""
    custom_response = await client.get("/health", headers={"X-Request-ID": "req-12345"})
    assert custom_response.headers["X-Request-ID"] == "req-12345"

    generated_response = await client.get("/health")
    assert generated_response.headers.get("X-Request-ID")


async def test_cors_headers_applied_for_allowed_origin(client: AsyncClient) -> None:
    """Configured CORS origins receive Access-Control-Allow-Origin headers."""
    response = await client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


async def test_not_found_returns_consistent_error_envelope(client: AsyncClient) -> None:
    """Unknown routes return structured ErrorResponse JSON."""
    response = await client.get("/api/v1/does-not-exist", headers={"X-Request-ID": "req-404"})
    payload = response.json()

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert payload["error"]["code"] == "http_404"
    assert payload["request_id"] == "req-404"


async def test_custom_and_unhandled_exceptions_are_formatted(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Centralized handlers format AppException and mask unhandled 500 errors."""
    from unittest.mock import AsyncMock

    from app.schemas.health import DependencyCheck

    monkeypatch.setattr(
        "app.main.check_database_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=1.0)),
    )
    monkeypatch.setattr(
        "app.main.check_redis_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=0.5)),
    )

    app = create_app(test_settings)

    @app.get("/_test/app-error")
    async def trigger_app_error() -> None:
        raise AppException("Bad request state", status_code=400, code="bad_state")

    @app.get("/_test/crash")
    async def trigger_crash() -> None:
        raise RuntimeError("sensitive internal trace")

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            app_err_resp = await ac.get("/_test/app-error")
            assert app_err_resp.status_code == status.HTTP_400_BAD_REQUEST
            assert app_err_resp.json()["error"]["code"] == "bad_state"

            crash_resp = await ac.get("/_test/crash")
            assert crash_resp.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
            crash_body = crash_resp.json()
            assert crash_body["error"]["code"] == "internal_server_error"
            assert "sensitive internal trace" not in crash_body["error"]["message"]
