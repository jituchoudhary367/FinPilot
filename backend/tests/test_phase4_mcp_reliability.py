"""Phase 4 reliability tests: timeouts, retries, circuit breaker, fallback, rate limit, cache."""

import asyncio
from collections.abc import Callable
from uuid import UUID

import pytest
from httpx import AsyncClient
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.conftest import register_and_get_headers


async def _register_ws(
    ac: AsyncClient,
    live_app: object,
    prefix: str,
) -> tuple[dict[str, str], str]:
    _, csrf_headers = await register_and_get_headers(
        ac, live_app, full_name=f"{prefix} Owner", email_prefix=prefix
    )
    ws_resp = await ac.post(
        "/api/v1/workspaces",
        json={"name": f"{prefix}-workspace"},
        headers=csrf_headers,
    )
    assert ws_resp.status_code == 201, ws_resp.text
    ws_id = str(ws_resp.json()["id"])
    headers = {**csrf_headers, "X-Workspace-ID": ws_id}
    return headers, ws_id


async def _register_discover_approve_grant(
    ac: AsyncClient,
    headers: dict[str, str],
    *,
    name: str,
    provider_code: str,
    tool_names: list[str],
    rate_limit: int = 60,
    cache_ttl: int = 300,
    fallback_server_id: str | None = None,
    server_tag: str = "MOCK",
) -> tuple[str, dict[str, str]]:
    srv_resp = await ac.post(
        "/api/v1/mcp/servers",
        headers=headers,
        json={
            "name": name,
            "provider_code": provider_code,
            "description": f"Reliability test server {name}",
            "server_type": "internal_adapter",
            "transport_type": "stdio",
            "connection_config": {
                "command": "python",
                "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
                "env": {"MOCK_MCP_SERVER_TAG": server_tag},
            },
            "provider_category": "market_data_provider",
            "trust_tier": "tier_2",
            "rate_limit_per_minute": rate_limit,
            "cache_ttl_seconds": cache_ttl,
            "fallback_server_id": fallback_server_id,
        },
    )
    assert srv_resp.status_code == 201, srv_resp.text
    server_id = srv_resp.json()["id"]

    disc = await ac.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=headers)
    assert disc.status_code == 200, disc.text
    tools_by_name = {t["tool_name"]: t["id"] for t in disc.json()["tools"]}

    granted: dict[str, str] = {}
    for tname in tool_names:
        tid = tools_by_name[tname]
        assert (
            await ac.post(f"/api/v1/mcp/tools/{tid}/approve", headers=headers, json={})
        ).status_code == 200
        assert (
            await ac.post(
                "/api/v1/mcp/permissions",
                headers=headers,
                json={
                    "agent_identity": "market_research_agent",
                    "server_id": server_id,
                    "tool_id": tid,
                    "permission_level": "execute",
                },
            )
        ).status_code == 201
        granted[tname] = tid
    return server_id, granted


async def test_circuit_breaker_transitions_retries_timeouts_and_fallback_attribution(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Retries/timeouts trip circuit OPEN, trigger fallback preserving origin, and recover."""
    async with make_live_client() as ac:
        headers, _ = await _register_ws(ac, live_app, "p4-cb")
        # Fallback server (SEC_EDGAR) without fallback of its own
        fb_srv_id, _ = await _register_discover_approve_grant(
            ac,
            headers,
            name="fallback-sec-srv",
            provider_code="SEC_EDGAR",
            tool_names=["fail_transient_tool"],
            cache_ttl=0,
            server_tag="FALLBACK_SEC",
        )
        # Primary server (ALPHA_VANTAGE) WITHOUT fallback first so we verify circuit OPEN directly
        pri_srv_id, pri_tools = await _register_discover_approve_grant(
            ac,
            headers,
            name="primary-av-srv",
            provider_code="ALPHA_VANTAGE",
            tool_names=["fail_transient_tool", "get_financial_quote"],
            cache_ttl=0,
            server_tag="PRIMARY_AV",
        )
        fail_tid = pri_tools["fail_transient_tool"]

        # 1. Timeout call -> retries and returns 504 TIMEOUT, failure_count=1
        t_resp = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": pri_srv_id,
                "tool_id": fail_tid,
                "agent_identity": "market_research_agent",
                "arguments": {"mode": "timeout"},
            },
        )
        assert t_resp.status_code == 504, t_resp.text
        assert t_resp.json()["error"]["code"] == "mcp_execution_timeout"

        # 2. Second transient failure -> retries exhaust & circuit trips to OPEN (threshold=2)
        err_resp = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": pri_srv_id,
                "tool_id": fail_tid,
                "agent_identity": "market_research_agent",
                "arguments": {"mode": "error"},
            },
        )
        assert err_resp.status_code == 502, err_resp.text

        health = await ac.get(f"/api/v1/mcp/servers/{pri_srv_id}/health", headers=headers)
        assert health.status_code == 200
        assert health.json()["circuit_state"] == "open"
        assert health.json()["failure_count"] >= 2

        # 3. Call while circuit is OPEN without fallback -> immediate 503 circuit_open
        open_resp = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": pri_srv_id,
                "tool_id": fail_tid,
                "agent_identity": "market_research_agent",
                "arguments": {"mode": "ok"},
            },
        )
        assert open_resp.status_code == 503
        assert open_resp.json()["error"]["code"] == "mcp_circuit_open"

        # 4. Attach fallback server to primary while OPEN -> fails over preserving origin
        assert (
            await ac.patch(
                f"/api/v1/mcp/servers/{pri_srv_id}",
                headers=headers,
                json={"fallback_server_id": fb_srv_id},
            )
        ).status_code == 200

        fb_exec = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": pri_srv_id,
                "tool_id": fail_tid,
                "agent_identity": "market_research_agent",
                "arguments": {"mode": "ok"},
            },
        )
        assert fb_exec.status_code == 200, fb_exec.text
        fb_body = fb_exec.json()
        assert fb_body["provider_code"] == "SEC_EDGAR"
        assert fb_body["source_metadata"]["provider_code"] == "SEC_EDGAR"
        assert fb_body["source_metadata"]["original_provider_code"] == "ALPHA_VANTAGE"
        assert fb_body["source_metadata"]["fallback_used"] is True
        assert fb_body["result"]["provider"] == "FALLBACK_SEC"

        # 5. Wait for recovery window (MCP_CIRCUIT_RECOVERY_SECONDS=2.0) -> HALF_OPEN -> CLOSED
        await asyncio.sleep(2.1)
        recover_exec = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": pri_srv_id,
                "tool_id": fail_tid,
                "agent_identity": "market_research_agent",
                "arguments": {"mode": "ok"},
            },
        )
        assert recover_exec.status_code == 200, recover_exec.text
        assert recover_exec.json()["source_metadata"]["fallback_used"] is False
        assert recover_exec.json()["result"]["provider"] == "PRIMARY_AV"

        health_closed = await ac.get(f"/api/v1/mcp/servers/{pri_srv_id}/health", headers=headers)
        assert health_closed.json()["circuit_state"] == "closed"
        assert health_closed.json()["failure_count"] == 0

        # Verify retry_count & timeout/circuit telemetry logs exist
        execs = (await ac.get("/api/v1/mcp/executions", headers=headers)).json()["items"]
        statuses = {item["execution_status"] for item in execs}
        assert "timeout" in statuses
        assert "circuit_open" in statuses
        assert "success" in statuses
        assert any(item["retry_count"] >= 1 for item in execs)


async def test_rate_limiting_caching_redis_resilience_validation_and_telemetry(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rate limit 429, workspace-isolated cache hits, Redis fallback, schema errors, telemetry."""
    async with make_live_client() as ac_a, make_live_client() as ac_b:
        headers_a, _ = await _register_ws(ac_a, live_app, "p4-rel-a")
        headers_b, _ = await _register_ws(ac_b, live_app, "p4-rel-b")
        srv_a, tools_a = await _register_discover_approve_grant(
            ac_a,
            headers_a,
            name="cache-rl-srv-a",
            provider_code="FRED",
            tool_names=["get_financial_quote", "get_oversized_payload", "get_macro_series"],
            rate_limit=3,
            cache_ttl=120,
            server_tag="WS_A",
        )
        srv_b, tools_b = await _register_discover_approve_grant(
            ac_b,
            headers_b,
            name="cache-rl-srv-b",
            provider_code="FRED",
            tool_names=["get_financial_quote"],
            rate_limit=10,
            cache_ttl=120,
            server_tag="WS_B",
        )
        quote_a = tools_a["get_financial_quote"]
        oversized_a = tools_a["get_oversized_payload"]
        macro_a = tools_a["get_macro_series"]

        # 1. Input JSON Schema validation failure (missing required 'ticker') -> 422
        bad_input = await ac_a.post(
            "/api/v1/mcp/execute",
            headers=headers_a,
            json={
                "server_id": srv_a,
                "tool_id": quote_a,
                "agent_identity": "market_research_agent",
                "arguments": {},
            },
        )
        assert bad_input.status_code == 422
        assert bad_input.json()["error"]["code"] == "mcp_input_validation_failed"

        # 2. Oversized request payload -> 422
        oversized_req = await ac_a.post(
            "/api/v1/mcp/execute",
            headers=headers_a,
            json={
                "server_id": srv_a,
                "tool_id": quote_a,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "A" * 9000},
            },
        )
        assert oversized_req.status_code == 422
        assert oversized_req.json()["error"]["code"] == "mcp_payload_too_large"

        # 3. Output JSON Schema validation failure -> update output_schema strictly & test -> 502
        async with db_admin_session_factory() as db:
            bad_schema_json = '{"type": "object", "required": ["nonexistent_required_field"]}'
            await db.execute(
                text("UPDATE mcp_tools SET output_schema = CAST(:schema AS jsonb) WHERE id = :tid"),
                {"schema": bad_schema_json, "tid": UUID(macro_a)},
            )
            await db.commit()

        bad_output = await ac_a.post(
            "/api/v1/mcp/execute",
            headers=headers_a,
            json={
                "server_id": srv_a,
                "tool_id": macro_a,
                "agent_identity": "market_research_agent",
                "arguments": {"series_id": "GDP"},
                "bypass_cache": True,
            },
        )
        assert bad_output.status_code == 502
        assert bad_output.json()["error"]["code"] == "mcp_output_validation_failed"

        # 4. Cache miss -> cache hit -> workspace isolation of cache!
        r1 = await ac_a.post(
            "/api/v1/mcp/execute",
            headers=headers_a,
            json={
                "server_id": srv_a,
                "tool_id": quote_a,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "GOOGL"},
            },
        )
        assert r1.status_code == 200
        assert r1.json()["cache_status"] == "miss"
        assert r1.json()["result"]["provider"] == "WS_A"

        r2 = await ac_a.post(
            "/api/v1/mcp/execute",
            headers=headers_a,
            json={
                "server_id": srv_a,
                "tool_id": quote_a,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "GOOGL"},
            },
        )
        assert r2.status_code == 200
        assert r2.json()["cache_status"] == "hit"
        assert r2.json()["result"]["provider"] == "WS_A"

        # Workspace B identical ticker argument must NOT read Workspace A cache
        rb = await ac_b.post(
            "/api/v1/mcp/execute",
            headers=headers_b,
            json={
                "server_id": srv_b,
                "tool_id": tools_b["get_financial_quote"],
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "GOOGL"},
            },
        )
        assert rb.status_code == 200
        assert rb.json()["cache_status"] == "miss"
        assert rb.json()["result"]["provider"] == "WS_B"

        # 5. Oversized tool output -> 502 mcp_response_too_large (consumes rate limit #3)
        big_res = await ac_a.post(
            "/api/v1/mcp/execute",
            headers=headers_a,
            json={
                "server_id": srv_a,
                "tool_id": oversized_a,
                "agent_identity": "market_research_agent",
                "arguments": {"size_bytes": 10000},
                "bypass_cache": True,
            },
        )
        assert big_res.status_code == 502
        assert big_res.json()["error"]["code"] == "mcp_response_too_large"

        # Any uncached call now exceeds rate_limit=3 -> 429!
        rl_resp = await ac_a.post(
            "/api/v1/mcp/execute",
            headers=headers_a,
            json={
                "server_id": srv_a,
                "tool_id": quote_a,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "AMZN"},
                "bypass_cache": True,
            },
        )
        assert rl_resp.status_code == 429
        assert rl_resp.json()["error"]["code"] == "mcp_rate_limited"

        # 6. Redis outage resilience: Workspace B continues serving even if Redis raises RedisError
        redis_client = live_app.state.redis_client  # type: ignore[attr-defined]

        async def _broken_redis(*args: object, **kwargs: object) -> object:
            raise RedisError("Simulated Redis outage")

        class _BrokenPipe:
            def incr(self, *args: object, **kwargs: object) -> None:
                return None

            def expire(self, *args: object, **kwargs: object) -> None:
                return None

            async def execute(self) -> list[int]:
                raise RedisError("Simulated Redis pipeline outage")

            async def __aenter__(self) -> "_BrokenPipe":
                return self

            async def __aexit__(self, *args: object) -> None:
                return None

        monkeypatch.setattr(redis_client, "get", _broken_redis)
        monkeypatch.setattr(redis_client, "set", _broken_redis)
        monkeypatch.setattr(redis_client, "pipeline", lambda **kw: _BrokenPipe())

        resilient = await ac_b.post(
            "/api/v1/mcp/execute",
            headers=headers_b,
            json={
                "server_id": srv_b,
                "tool_id": tools_b["get_financial_quote"],
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "TSLA"},
            },
        )
        assert resilient.status_code == 200, resilient.text
        assert resilient.json()["result"]["ticker"] == "TSLA"

        # 7. Telemetry summary & truthful provider compatibility matrix
        tel = await ac_a.get("/api/v1/mcp/telemetry", headers=headers_a)
        assert tel.status_code == 200, tel.text
        tel_json = tel.json()
        assert tel_json["total_executions"] >= 5
        assert tel_json["cache_hits"] >= 1
        assert tel_json["validation_failed_count"] >= 3
        assert tel_json["rate_limited_count"] >= 1
        matrix = {row["provider_code"]: row for row in tel_json["provider_matrix"]}
        assert matrix["ALPHA_VANTAGE"]["official_mcp_available"] is True
        assert matrix["SEC_EDGAR"]["status"] == "IMPLEMENTED"
        assert matrix["RBI"]["status"] == "PENDING"
        assert matrix["NSE"]["status"] == "UNSUPPORTED"
