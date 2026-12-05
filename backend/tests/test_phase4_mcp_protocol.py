"""Phase 4 integration tests: stdio & Streamable HTTP MCP, discovery, schema drift."""

import asyncio
import contextlib
import socket
import threading
import time
from collections.abc import Callable
from uuid import UUID

import uvicorn
from httpx import AsyncClient

from tests.conftest import register_and_get_headers
from tests.fixtures.mock_mcp_server import create_mock_mcp_server


def _get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@contextlib.contextmanager
def _run_streamable_http_mock_server():
    port = _get_free_port()
    mcp_app = create_mock_mcp_server(host="127.0.0.1", port=port)
    asgi_app = mcp_app.streamable_http_app()
    config = uvicorn.Config(
        asgi_app,
        host="127.0.0.1",
        port=port,
        log_level="error",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.monotonic() + 5.0
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    try:
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        server.should_exit = True
        thread.join(timeout=3.0)


async def _setup_workspace(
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
    workspace_id = str(ws_resp.json()["id"])
    headers = {**csrf_headers, "X-Workspace-ID": workspace_id}
    return headers, workspace_id


async def test_stdio_mcp_lifecycle_discover_approve_execute_disconnect(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Register a stdio FastMCP server, connect, discover, approve, grant, execute, disconnect."""
    async with make_live_client() as ac:
        headers, workspace_id = await _setup_workspace(ac, live_app, "p4-stdio")
        srv_resp = await ac.post(
            "/api/v1/mcp/servers",
            headers=headers,
            json={
                "name": "mock-stdio-primary",
                "provider_code": "ALPHA_VANTAGE",
                "description": "Local stdio mock FastMCP server for quote and macro tools",
                "server_type": "internal_adapter",
                "transport_type": "stdio",
                "connection_config": {
                    "command": "python",
                    "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
                    "env": {"MOCK_MCP_SERVER_TAG": "STDIO_MOCK"},
                },
                "provider_category": "market_data_provider",
                "trust_tier": "tier_2",
                "rate_limit_per_minute": 30,
                "cache_ttl_seconds": 120,
            },
        )
        assert srv_resp.status_code == 201, srv_resp.text
        server_id = srv_resp.json()["id"]

        # Connect over stdio protocol
        conn_resp = await ac.post(f"/api/v1/mcp/servers/{server_id}/connect", headers=headers)
        assert conn_resp.status_code == 200, conn_resp.text
        assert conn_resp.json()["status"] == "connected"
        assert conn_resp.json()["health_status"] == "healthy"

        # Discover tools
        disc_resp = await ac.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=headers)
        assert disc_resp.status_code == 200, disc_resp.text
        disc = disc_resp.json()
        assert disc["discovered_count"] >= 5
        assert disc["created_count"] == disc["discovered_count"]

        tools_by_name = {t["tool_name"]: t for t in disc["tools"]}
        assert "get_financial_quote" in tools_by_name
        assert tools_by_name["get_financial_quote"]["access_mode"] == "read"
        assert tools_by_name["get_financial_quote"]["approval_status"] == "discovered"
        assert tools_by_name["get_financial_quote"]["is_enabled"] is False
        assert tools_by_name["update_portfolio_position"]["access_mode"] == "write"

        quote_tool_id = tools_by_name["get_financial_quote"]["id"]

        # Approve read-only tool
        app_resp = await ac.post(
            f"/api/v1/mcp/tools/{quote_tool_id}/approve",
            headers=headers,
            json={"data_category": "market_data", "reason": "Approved for quote lookup"},
        )
        assert app_resp.status_code == 200, app_resp.text
        assert app_resp.json()["approval_status"] == "approved"
        assert app_resp.json()["is_enabled"] is True

        # Grant explicit permission to Market Research Agent
        perm_resp = await ac.post(
            "/api/v1/mcp/permissions",
            headers=headers,
            json={
                "agent_identity": "market_research_agent",
                "server_id": server_id,
                "tool_id": quote_tool_id,
                "permission_level": "execute",
            },
        )
        assert perm_resp.status_code == 201, perm_resp.text

        # Execute tool via gateway
        exec_resp = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": server_id,
                "tool_id": quote_tool_id,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "aapl"},
                "correlation_id": "corr-stdio-001",
            },
        )
        assert exec_resp.status_code == 200, exec_resp.text
        body = exec_resp.json()
        assert body["status"] == "success"
        assert body["validation_status"] == "valid"
        assert body["cache_status"] == "miss"
        assert body["result"]["ticker"] == "AAPL"
        assert body["result"]["price"] == 195.42
        assert body["source_metadata"]["provider_code"] == "ALPHA_VANTAGE"
        assert body["source_metadata"]["fallback_used"] is False
        assert "FinPilot MCP Gateway" in body["source_metadata"]["attribution"]

        # Health check shows protocol_connected=True
        health_resp = await ac.get(f"/api/v1/mcp/servers/{server_id}/health", headers=headers)
        assert health_resp.status_code == 200
        assert health_resp.json()["protocol_connected"] is True
        assert health_resp.json()["discovered_tool_count"] == disc["discovered_count"]

        # Disconnect cleanly
        disc_conn = await ac.post(f"/api/v1/mcp/servers/{server_id}/disconnect", headers=headers)
        assert disc_conn.status_code == 200
        health_after = await ac.get(f"/api/v1/mcp/servers/{server_id}/health", headers=headers)
        assert health_after.json()["protocol_connected"] is False

        # Verify persisted execution log
        exec_id = body["execution_id"]
        log_resp = await ac.get(f"/api/v1/mcp/executions/{exec_id}", headers=headers)
        assert log_resp.status_code == 200
        assert log_resp.json()["workspace_id"] == workspace_id
        assert log_resp.json()["correlation_id"] == "corr-stdio-001"


async def test_streamable_http_mcp_discover_and_execute(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Connect to a live Streamable HTTP FastMCP server, discover, approve, and execute."""
    with _run_streamable_http_mock_server() as http_url:
        async with make_live_client() as ac:
            headers, _ = await _setup_workspace(ac, live_app, "p4-http")
            srv_resp = await ac.post(
                "/api/v1/mcp/servers",
                headers=headers,
                json={
                    "name": "mock-http-server",
                    "provider_code": "FRED",
                    "description": "Local Streamable HTTP FastMCP test server",
                    "server_type": "community_adapter",
                    "transport_type": "streamable_http",
                    "connection_config": {"url": http_url},
                    "provider_category": "central_bank",
                    "trust_tier": "tier_1",
                    "cache_ttl_seconds": 0,
                },
            )
            assert srv_resp.status_code == 201, srv_resp.text
            server_id = srv_resp.json()["id"]

            disc_resp = await ac.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=headers)
            assert disc_resp.status_code == 200, disc_resp.text
            macro_tool = next(
                t for t in disc_resp.json()["tools"] if t["tool_name"] == "get_macro_series"
            )
            tool_id = macro_tool["id"]

            app_resp = await ac.post(
                f"/api/v1/mcp/tools/{tool_id}/approve",
                headers=headers,
                json={"data_category": "economic"},
            )
            assert app_resp.status_code == 200

            perm_resp = await ac.post(
                "/api/v1/mcp/permissions",
                headers=headers,
                json={
                    "agent_identity": "economic_research_agent",
                    "server_id": server_id,
                    "tool_id": tool_id,
                    "permission_level": "execute",
                },
            )
            assert perm_resp.status_code == 201

            exec_resp = await ac.post(
                "/api/v1/mcp/execute",
                headers=headers,
                json={
                    "server_id": server_id,
                    "tool_name": "get_macro_series",
                    "agent_identity": "economic_research_agent",
                    "arguments": {"series_id": "cpi"},
                },
            )
            assert exec_resp.status_code == 200, exec_resp.text
            body = exec_resp.json()
            assert body["status"] == "success"
            assert body["cache_status"] == "bypass"
            assert body["result"]["series_id"] == "CPI"
            assert body["source_metadata"]["provider_code"] == "FRED"


async def test_schema_drift_triggers_schema_changed_and_requires_reapproval(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Approved tool schema changes on re-discovery disable execution until re-approved."""
    async with make_live_client() as ac:
        headers, _ = await _setup_workspace(ac, live_app, "p4-schema")
        srv_resp = await ac.post(
            "/api/v1/mcp/servers",
            headers=headers,
            json={
                "name": "schema-drift-server",
                "provider_code": "ALPHA_VANTAGE",
                "description": "Server whose schema will mutate between discoveries",
                "server_type": "internal_adapter",
                "transport_type": "stdio",
                "connection_config": {
                    "command": "python",
                    "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
                    "env": {"MOCK_MCP_SCHEMA_V2": "0"},
                },
                "provider_category": "market_data_provider",
                "trust_tier": "tier_2",
            },
        )
        server_id = srv_resp.json()["id"]
        disc1 = await ac.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=headers)
        quote_tool = next(
            t for t in disc1.json()["tools"] if t["tool_name"] == "get_financial_quote"
        )
        tool_id = quote_tool["id"]
        orig_fp = quote_tool["schema_fingerprint"]

        assert (
            await ac.post(f"/api/v1/mcp/tools/{tool_id}/approve", headers=headers, json={})
        ).status_code == 200
        assert (
            await ac.post(
                "/api/v1/mcp/permissions",
                headers=headers,
                json={
                    "agent_identity": "market_research_agent",
                    "server_id": server_id,
                    "tool_id": tool_id,
                    "permission_level": "execute",
                },
            )
        ).status_code == 201

        # Update server env to emit v2 schema -> disconnects old session cleanly
        patch_resp = await ac.patch(
            f"/api/v1/mcp/servers/{server_id}",
            headers=headers,
            json={
                "connection_config": {
                    "command": "python",
                    "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
                    "env": {"MOCK_MCP_SCHEMA_V2": "1"},
                }
            },
        )
        assert patch_resp.status_code == 200

        # Re-discover -> must flag schema_changed and disable execution
        disc2 = await ac.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=headers)
        assert disc2.status_code == 200
        assert disc2.json()["schema_changed_count"] >= 1
        updated_quote = next(
            t for t in disc2.json()["tools"] if t["tool_name"] == "get_financial_quote"
        )
        assert updated_quote["schema_fingerprint"] != orig_fp
        assert updated_quote["approval_status"] == "schema_changed"
        assert updated_quote["is_enabled"] is False
        assert "exchange" in updated_quote["input_schema"].get("properties", {})

        # Execution must now be rejected until re-approved
        blocked = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": server_id,
                "tool_id": tool_id,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "MSFT"},
            },
        )
        assert blocked.status_code == 403
        assert blocked.json()["error"]["code"] == "mcp_tool_schema_changed"

        # Re-approve and execute cleanly with v2 arguments
        reapp = await ac.post(f"/api/v1/mcp/tools/{tool_id}/approve", headers=headers, json={})
        assert reapp.status_code == 200
        assert reapp.json()["approval_status"] == "approved"

        ok = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": server_id,
                "tool_id": tool_id,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "MSFT", "exchange": "NASDAQ"},
                "bypass_cache": True,
            },
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["result"]["ticker"] == "MSFT:NASDAQ"


async def test_unexpected_process_termination_recovers_cleanly(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Unexpected stdio session termination recovers cleanly on subsequent reconnect/call."""
    async with make_live_client() as ac:
        headers, workspace_id = await _setup_workspace(ac, live_app, "p4-crash")
        srv_resp = await ac.post(
            "/api/v1/mcp/servers",
            headers=headers,
            json={
                "name": "crash-recovery-server",
                "provider_code": "WORLD_BANK",
                "description": "Server to test unexpected session termination",
                "server_type": "internal_adapter",
                "transport_type": "stdio",
                "connection_config": {
                    "command": "python",
                    "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
                },
                "provider_category": "multilateral_institution",
                "trust_tier": "tier_1",
            },
        )
        server_id = srv_resp.json()["id"]
        disc = await ac.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=headers)
        tool_id = next(
            t["id"] for t in disc.json()["tools"] if t["tool_name"] == "get_financial_quote"
        )
        await ac.post(f"/api/v1/mcp/tools/{tool_id}/approve", headers=headers, json={})
        await ac.post(
            "/api/v1/mcp/permissions",
            headers=headers,
            json={
                "agent_identity": "economic_research_agent",
                "server_id": server_id,
                "tool_id": tool_id,
                "permission_level": "execute",
            },
        )

        # Simulate unexpected underlying session death
        conn_mgr = live_app.state.mcp_connection_manager  # type: ignore[attr-defined]
        managed = conn_mgr._sessions[(UUID(workspace_id), UUID(server_id))]
        await managed.close()
        await asyncio.sleep(0.05)

        health = await ac.get(f"/api/v1/mcp/servers/{server_id}/health", headers=headers)
        assert health.json()["protocol_connected"] is False

        # Gateway seamlessly reconnects on next execution call
        exec_resp = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": server_id,
                "tool_id": tool_id,
                "agent_identity": "economic_research_agent",
                "arguments": {"ticker": "NVDA"},
            },
        )
        assert exec_resp.status_code == 200, exec_resp.text
        assert exec_resp.json()["result"]["ticker"] == "NVDA"
