"""Shared pytest fixtures for FinPilot backend and security integration tests."""

import os
from collections.abc import AsyncIterator, Callable
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.core.security import CSRF_COOKIE_NAME, CSRF_HEADER_NAME
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated unit-test settings without external DB requirements."""
    return Settings(
        APP_NAME="FinPilot-Test",
        APP_ENV="test",
        APP_VERSION="0.1.0-test",
        LOG_LEVEL="WARNING",
        CORS_ORIGINS=["http://localhost:3000"],
        POSTGRES_HOST="localhost",
        POSTGRES_PORT=5432,
        POSTGRES_DB="finpilot_test",
        POSTGRES_USER="finpilot",
        POSTGRES_PASSWORD="test_password",
        REDIS_HOST="localhost",
        REDIS_PORT=6379,
        REDIS_DB=0,
    )


@pytest.fixture
async def client(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncClient]:
    """Provide an AsyncClient wired to the FastAPI app with mocked dependency probes."""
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
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            yield ac


@pytest.fixture
def live_settings() -> Settings:
    """Provide isolated test-database settings (never mutates development database)."""
    base = get_settings()
    test_db_name = os.getenv("TEST_POSTGRES_DB", "finpilot_test")
    return base.model_copy(
        update={
            "APP_ENV": "test",
            "LOG_LEVEL": "WARNING",
            "POSTGRES_DB": test_db_name,
            "AUTH_RATE_LIMIT_MAX_ATTEMPTS": 50,
            "AUTH_RATE_LIMIT_WINDOW_SECONDS": 60,
            "MCP_ALLOWED_STDIO_SCRIPT_PREFIXES": ["app.mcp.", "tests."],
            "MCP_ALLOWED_REMOTE_HOSTS": ["mcp.alphavantage.co", "127.0.0.1", "localhost"],
            "MCP_CONNECT_TIMEOUT_SECONDS": 45.0,
            "MCP_EXECUTE_TIMEOUT_SECONDS": 2.0,
            "MCP_REQUEST_DEADLINE_SECONDS": 6.0,
            "MCP_MAX_PAYLOAD_BYTES": 8192,
            "MCP_CIRCUIT_FAILURE_THRESHOLD": 2,
            "MCP_CIRCUIT_RECOVERY_SECONDS": 2.0,
        }
    )


@pytest.fixture
async def db_admin_session_factory(
    live_settings: Settings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """Provide a superuser/owner session factory strictly for test setup/teardown."""
    engine = create_async_engine(live_settings.sqlalchemy_database_url, pool_pre_ping=True)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    try:
        yield factory
    finally:
        await engine.dispose()


@pytest.fixture
async def live_app(
    live_settings: Settings,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[object]:
    """Provide a live FastAPI app connected to PostgreSQL (non-superuser role) and Redis."""
    created_emails: list[str] = []
    created_source_codes: list[str] = []
    app = create_app(live_settings)
    app.state._test_created_emails = created_emails
    app.state._test_created_source_codes = created_source_codes
    async with app.router.lifespan_context(app):
        yield app

    if created_emails or created_source_codes:
        async with db_admin_session_factory() as cleanup:
            if created_emails:
                await cleanup.execute(
                    text(
                        "DELETE FROM audit_logs WHERE actor_user_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM report_shares WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM report_exports WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM research_report_versions WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM research_reports WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM quality_feedback WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM regression_comparisons WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM evaluation_case_results WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM evaluation_runs WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM quality_gate_outcomes WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM claim_verifications WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM research_qa_reports WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM guardrail_violations WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM llm_execution_records WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM execution_checkpoints WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM workflow_events WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM agent_outputs WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM agent_executions WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM workflow_dependencies WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM workflow_tasks WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM workflow_executions WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM workflow_plans WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM research_runs WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM data_lineage_links WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM calculation_records WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM reconciliation_records WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM validation_results WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM data_processing_stages WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM data_processing_runs WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "UPDATE raw_data_records SET supersedes_raw_record_id = NULL "
                        "WHERE workspace_id IN (SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM raw_data_records WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM mcp_executions WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM mcp_tool_permissions WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM mcp_credentials WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM mcp_tools WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "UPDATE mcp_servers SET fallback_server_id = NULL WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM mcp_servers WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM financial_metrics WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM financial_statements WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM market_data WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM economic_indicators WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM evidence_records WHERE workspace_id IN "
                        "(SELECT id FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails)))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text(
                        "DELETE FROM workspaces WHERE owner_id IN "
                        "(SELECT id FROM users WHERE email = ANY(:emails))"
                    ),
                    {"emails": created_emails},
                )
                await cleanup.execute(
                    text("DELETE FROM users WHERE email = ANY(:emails)"),
                    {"emails": created_emails},
                )
            if created_source_codes:
                await cleanup.execute(
                    text("DELETE FROM sources WHERE provider_code = ANY(:codes)"),
                    {"codes": created_source_codes},
                )
            await cleanup.execute(text("DELETE FROM agent_registrations WHERE version LIKE '9.%'"))
            await cleanup.commit()


@pytest.fixture
def make_live_client(live_app: object) -> Callable[[], AsyncClient]:
    """Factory creating isolated AsyncClient cookie jars against the live test app."""

    def _factory() -> AsyncClient:
        transport = ASGITransport(app=live_app, raise_app_exceptions=False)  # type: ignore[arg-type]
        return AsyncClient(transport=transport, base_url="http://testserver")

    return _factory


async def register_and_get_headers(
    ac: AsyncClient,
    live_app: object,
    *,
    full_name: str,
    email_prefix: str,
    password: str = "StrongPass123!",
) -> tuple[dict[str, object], dict[str, str]]:
    """Register a unique test user and return (response_json, csrf_headers)."""
    email = f"{email_prefix}-{uuid4().hex[:10]}@example.com"
    live_app.state._test_created_emails.append(email)  # type: ignore[attr-defined]
    response = await ac.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert response.status_code == 201, response.text
    csrf = response.cookies.get(CSRF_COOKIE_NAME) or response.json()["csrf_token"]
    return response.json(), {CSRF_HEADER_NAME: csrf}
