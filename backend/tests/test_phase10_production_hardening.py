"""Production hardening, security, observability, rate limit, & cost-control tests."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi import status
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.errors import AppException
from app.core.logging import JsonLogFormatter, redact_sensitive_value
from app.main import create_app
from app.models.orchestration import LLMExecutionRecord
from app.observability.context import bind_observability_context
from app.observability.cost import enforce_workspace_token_budget
from app.schemas.health import DependencyCheck
from tests.test_phase7_e2e_workflows import _setup_workspace


def _valid_prod_kwargs() -> dict[str, object]:
    return {
        "APP_ENV": "production",
        "DEBUG": False,
        "COOKIE_SECURE": True,
        "COOKIE_SAMESITE": "strict",
        "POSTGRES_PASSWORD": "ProdPostgresStrongPassword!2026",
        "APP_DB_PASSWORD": "ProdAppDbStrongPassword!2026",
        "REDIS_PASSWORD": "ProdRedisStrongPassword!2026",
        "JWT_SECRET_KEY": "prod_jwt_secret_key_that_is_over_32_bytes_long",
        "TOKEN_HASH_SECRET": "prod_token_hash_secret_over_32_bytes_long",
        "MCP_CREDENTIAL_ENCRYPTION_KEY": "prod_mcp_encryption_secret_over_32_bytes_long",
        "TRUSTED_HOSTS": ["app.finpilot.example.com"],
        "CORS_ORIGINS": ["https://app.finpilot.example.com"],
        "CELERY_TASK_ALWAYS_EAGER": False,
        "METRICS_ENABLED": True,
        "METRICS_BEARER_TOKEN": "prod_metrics_bearer_token_24_plus",
    }


def test_production_and_staging_config_fail_fast() -> None:
    """Verify strict startup failure when production/staging security settings are unsafe."""
    prod_ok = Settings(**_valid_prod_kwargs())  # type: ignore[arg-type]
    assert prod_ok.APP_ENV == "production"

    # Placeholder password, insecure cookies, wildcard hosts, HTTP CORS, missing Redis/metrics auth
    for bad_override in (
        {"JWT_SECRET_KEY": "change_me_dev_jwt_secret_key_at_least_32_bytes"},
        {"POSTGRES_PASSWORD": "change_me_postgres_password"},
        {"COOKIE_SECURE": False},
        {"DEBUG": True},
        {"REDIS_PASSWORD": None, "REDIS_URL": None},
        {"TRUSTED_HOSTS": ["*"]},
        {"CORS_ORIGINS": ["http://app.finpilot.example.com"]},
        {"CELERY_TASK_ALWAYS_EAGER": True},
        {"METRICS_BEARER_TOKEN": "short"},
    ):
        cfg = {**_valid_prod_kwargs(), **bad_override}
        with pytest.raises(ValidationError):
            Settings(**cfg)  # type: ignore[arg-type]

    # Staging also blocks placeholder secrets cleanly
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="staging",
            JWT_SECRET_KEY="change_me_dev_jwt_secret_key_at_least_32_bytes",
            POSTGRES_PASSWORD="StrongStagingPostgresPassword!",
            APP_DB_PASSWORD="StrongStagingAppPassword!",
            TOKEN_HASH_SECRET="staging_token_hash_secret_32_bytes_long",
            MCP_CREDENTIAL_ENCRYPTION_KEY="staging_mcp_secret_32_bytes_long_val",
        )


def test_structured_log_redaction_and_trace_injection() -> None:
    """Verify sensitive credentials are masked and trace/workspace IDs appear in JSON logs."""
    formatter = JsonLogFormatter(service="finpilot", environment="production", redact=True)
    with bind_observability_context(
        trace_id="0123456789abcdef0123456789abcdef",
        request_id="req-999",
        workspace_id="ws-123",
    ):
        rec = logging.LogRecord(
            name="app.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Bearer secretJwtToken123 failed sk-testsecretkey999999 postgres://u:pw@db:5432/fp",
            args=(),
            exc_info=None,
        )
        rec.password = "PlaintextPass123!"
        rec.api_key = "real_provider_key"
        rendered = formatter.format(rec)

    assert "secretJwtToken123" not in rendered
    assert "sk-testsecretkey999999" not in rendered
    assert "pw@db" not in rendered
    assert "PlaintextPass123!" not in rendered
    assert "real_provider_key" not in rendered
    assert "[REDACTED]" in rendered
    assert "0123456789abcdef0123456789abcdef" in rendered
    assert "ws-123" in rendered
    assert redact_sensitive_value({"token": "abc"}) == {"token": "[REDACTED]"}


async def test_security_headers_body_limit_rate_limit_metrics_and_dependencies(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test security headers, TrustedHost, 413 payload limit, 429 rate limit, & /metrics."""
    monkeypatch.setattr(
        "app.main.check_database_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=1.0)),
    )
    monkeypatch.setattr(
        "app.main.check_redis_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=0.5)),
    )
    monkeypatch.setattr(
        "app.services.health.check_database_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=1.0)),
    )
    monkeypatch.setattr(
        "app.services.health.check_redis_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=0.5)),
    )

    hardened = test_settings.model_copy(
        update={
            "TRUSTED_HOSTS": ["testserver"],
            "REQUEST_MAX_BODY_BYTES": 1024,
            "API_RATE_LIMIT_ENABLED": True,
            "API_RATE_LIMIT_REQUESTS_PER_MINUTE": 10,
            "METRICS_ENABLED": True,
            "METRICS_BEARER_TOKEN": "metrics_secret_token_over_24_chars",
            "COOKIE_SECURE": True,
        }
    )
    app = create_app(hardened)

    async with app.router.lifespan_context(app):
        # Use in-memory fallback cleanly without external Redis socket delays if offline
        app.state.redis_client = None
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            # 1. Security headers + W3C traceparent echo on /api/v1/health
            resp = await ac.get(
                "/api/v1/health",
                headers={"traceparent": "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01"},
            )
            assert resp.status_code == 200
            assert resp.headers["x-content-type-options"] == "nosniff"
            assert resp.headers["x-frame-options"] == "DENY"
            assert "max-age=31536000" in resp.headers["strict-transport-security"]
            assert resp.headers["cache-control"] == "no-store"
            assert resp.headers["x-trace-id"] == "a" * 32
            assert resp.headers["x-ratelimit-limit"] == "10"

            # 2. TrustedHost rejects forged Host header
            bad_host = await ac.get("/health/live", headers={"Host": "evil.attacker.example"})
            assert bad_host.status_code == 400

            # 3. Payload size limit enforces 413
            oversized = await ac.post(
                "/api/v1/auth/login",
                content=b"x" * 2048,
                headers={"Content-Type": "application/json"},
            )
            assert oversized.status_code == 413
            assert oversized.json()["error"]["code"] == "payload_too_large"

            # 4. /health/live, /health/ready, and /health/dependencies
            assert (await ac.get("/health/live")).status_code == 200
            assert (await ac.get("/health/ready")).status_code == 200
            dep = await ac.get("/health/dependencies")
            assert dep.status_code == 200
            assert "required_dependencies" in dep.json()

            # 5. /metrics bearer auth enforcement & OpenMetrics payload
            assert (await ac.get("/metrics")).status_code == 401
            m_ok = await ac.get(
                "/metrics",
                headers={"Authorization": "Bearer metrics_secret_token_over_24_chars"},
            )
            assert m_ok.status_code == 200
            assert "finpilot_http_requests_total" in m_ok.text

            # 6. Global API rate limit enforces 429 cleanly
            statuses = []
            for _ in range(12):
                r = await ac.get("/api/v1/health")
                statuses.append(r.status_code)
            assert status.HTTP_429_TOO_MANY_REQUESTS in statuses


async def test_operations_usage_cost_budget_and_sql_injection_protection(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Verify workspace cost usage endpoint, daily token quota enforcement, & injection guards."""
    async with make_live_client() as ac_a, make_live_client() as ac_b:
        headers_a, ws_a, _uid_a = await _setup_workspace(ac_a, live_app, "p10-cost-a")
        headers_b, _ws_b, _uid_b = await _setup_workspace(ac_b, live_app, "p10-cost-b")

        # SQL injection / XSS strings in search query must not error or leak across tenants.
        sqli_resp = await ac_a.get(
            "/api/v1/research",
            headers=headers_a,
            params={"search": "'; DROP TABLE research_runs; -- <script>alert(1)</script>"},
        )
        assert sqli_resp.status_code == 200
        assert sqli_resp.json()["total"] == 0

        # Operations usage endpoint is workspace-scoped
        usage_a = await ac_a.get("/api/v1/operations/usage", headers=headers_a)
        assert usage_a.status_code == 200, usage_a.text
        u_json = usage_a.json()
        assert u_json["workspace_id"] == ws_a
        assert "daily_token_budget" in u_json

        # Insert persisted LLM token consumption record and test explicit 429 budget enforcement
        async with db_admin_session_factory() as db:
            db.add(
                LLMExecutionRecord(
                    id=uuid4(),
                    workspace_id=UUID(ws_a),
                    run_id=None,
                    agent_execution_id=None,
                    provider="mock",
                    model="finpilot-mock-structured-v1",
                    prompt_template_version="v1",
                    status="succeeded",
                    prompt_tokens=600,
                    completion_tokens=500,
                    total_tokens=1100,
                    latency_ms=10,
                    created_at=datetime.now(tz=UTC),
                )
            )
            await db.commit()

            strict_settings = Settings(LLM_ENABLED=True, WORKSPACE_DAILY_TOKEN_BUDGET=1000)
            with pytest.raises(AppException) as exc_info:
                await enforce_workspace_token_budget(
                    db, workspace_id=UUID(ws_a), settings=strict_settings
                )
            assert exc_info.value.status_code == 429
            assert exc_info.value.code == "workspace_token_budget_exceeded"

        # Workspace B remains unaffected by Workspace A's token usage
        usage_b = (await ac_b.get("/api/v1/operations/usage", headers=headers_b)).json()
        assert usage_b["tokens_used_24h"] == 0
