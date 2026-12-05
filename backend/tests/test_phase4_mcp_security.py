"""Phase 4 security tests: RBAC, Investment Committee, RLS isolation, SSRF, RCE, secrets."""

from collections.abc import Callable
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.db.session import set_db_tenant_context
from app.models.mcp_credential import MCPCredential
from app.models.mcp_execution import MCPExecution
from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.models.mcp_tool_permission import MCPToolPermission
from tests.conftest import register_and_get_headers


async def _register_user_with_workspace(
    ac: AsyncClient,
    live_app: object,
    prefix: str,
) -> tuple[dict[str, str], str, dict[str, object]]:
    data, csrf_headers = await register_and_get_headers(
        ac, live_app, full_name=f"{prefix} User", email_prefix=prefix
    )
    ws_resp = await ac.post(
        "/api/v1/workspaces",
        json={"name": f"{prefix}-workspace"},
        headers=csrf_headers,
    )
    assert ws_resp.status_code == 201, ws_resp.text
    ws_id = str(ws_resp.json()["id"])
    headers = {**csrf_headers, "X-Workspace-ID": ws_id}
    return headers, ws_id, data


async def test_rbac_tool_governance_write_block_and_investment_committee_restriction(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Verify RBAC bounds, read-only external policy, and Investment Committee deny."""
    async with (
        make_live_client() as ac_owner,
        make_live_client() as ac_member,
        make_live_client() as ac_viewer,
    ):
        owner_headers, ws_id, _ = await _register_user_with_workspace(
            ac_owner, live_app, "p4-sec-owner"
        )
        member_csrf, _, member_data = await _register_user_with_workspace(
            ac_member, live_app, "p4-sec-member"
        )
        viewer_csrf, _, viewer_data = await _register_user_with_workspace(
            ac_viewer, live_app, "p4-sec-viewer"
        )
        member_headers = {**member_csrf, "X-Workspace-ID": ws_id}
        viewer_headers = {**viewer_csrf, "X-Workspace-ID": ws_id}
        # Owner adds member and viewer to workspace
        assert (
            await ac_owner.post(
                f"/api/v1/workspaces/{ws_id}/members",
                headers=owner_headers,
                json={"email": member_data["user"]["email"], "role": "member"},
            )
        ).status_code == 201
        assert (
            await ac_owner.post(
                f"/api/v1/workspaces/{ws_id}/members",
                headers=owner_headers,
                json={"email": viewer_data["user"]["email"], "role": "viewer"},
            )
        ).status_code == 201

        # Viewer & Member cannot register MCP servers
        srv_payload = {
            "name": "sec-mock-server",
            "provider_code": "SEC_EDGAR",
            "description": "Security validation mock MCP server",
            "server_type": "internal_adapter",
            "transport_type": "stdio",
            "connection_config": {
                "command": "python",
                "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
            },
            "provider_category": "official_regulator",
            "trust_tier": "tier_1",
        }
        assert (
            await ac_viewer.post("/api/v1/mcp/servers", headers=viewer_headers, json=srv_payload)
        ).status_code == 403
        assert (
            await ac_member.post("/api/v1/mcp/servers", headers=member_headers, json=srv_payload)
        ).status_code == 403

        srv = (
            await ac_owner.post("/api/v1/mcp/servers", headers=owner_headers, json=srv_payload)
        ).json()
        server_id = srv["id"]

        # Viewer cannot view credential metadata or trigger discovery
        assert (
            await ac_viewer.get("/api/v1/mcp/credentials", headers=viewer_headers)
        ).status_code == 403
        assert (
            await ac_viewer.post(
                f"/api/v1/mcp/servers/{server_id}/discover", headers=viewer_headers
            )
        ).status_code == 403

        disc = (
            await ac_owner.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=owner_headers)
        ).json()
        tools_by_name = {t["tool_name"]: t for t in disc["tools"]}
        quote_id = tools_by_name["get_financial_quote"]["id"]
        write_id = tools_by_name["update_portfolio_position"]["id"]

        # Unapproved tool cannot be executed
        unapproved_exec = await ac_owner.post(
            "/api/v1/mcp/execute",
            headers=owner_headers,
            json={
                "server_id": server_id,
                "tool_id": quote_id,
                "agent_identity": "financial_statement_agent",
                "arguments": {"ticker": "AAPL"},
            },
        )
        assert unapproved_exec.status_code == 403
        assert unapproved_exec.json()["error"]["code"] == "mcp_tool_not_approved"

        # Write tool cannot be approved OR executed in Phase 4
        write_app = await ac_owner.post(
            f"/api/v1/mcp/tools/{write_id}/approve", headers=owner_headers, json={}
        )
        assert write_app.status_code == 403
        assert write_app.json()["error"]["code"] == "external_write_tool_forbidden"

        write_exec = await ac_owner.post(
            "/api/v1/mcp/execute",
            headers=owner_headers,
            json={
                "server_id": server_id,
                "tool_id": write_id,
                "agent_identity": "portfolio_analysis_agent",
                "arguments": {"ticker": "AAPL", "shares": 10},
            },
        )
        assert write_exec.status_code == 403

        # Approve read-only quote tool
        assert (
            await ac_owner.post(
                f"/api/v1/mcp/tools/{quote_id}/approve", headers=owner_headers, json={}
            )
        ).status_code == 200

        # Investment Committee agent cannot be granted external MCP permission OR execute
        ic_perm = await ac_owner.post(
            "/api/v1/mcp/permissions",
            headers=owner_headers,
            json={
                "agent_identity": "investment_committee_agent",
                "server_id": server_id,
                "tool_id": quote_id,
                "permission_level": "execute",
            },
        )
        assert ic_perm.status_code == 403
        assert ic_perm.json()["error"]["code"] == "investment_committee_external_mcp_forbidden"

        ic_exec = await ac_owner.post(
            "/api/v1/mcp/execute",
            headers=owner_headers,
            json={
                "server_id": server_id,
                "tool_id": quote_id,
                "agent_identity": "investment_committee_agent",
                "arguments": {"ticker": "AAPL"},
            },
        )
        assert ic_exec.status_code == 403
        assert ic_exec.json()["error"]["code"] == "investment_committee_external_mcp_forbidden"

        # Without explicit permission grant, approved agent still denied
        no_perm_exec = await ac_member.post(
            "/api/v1/mcp/execute",
            headers=member_headers,
            json={
                "server_id": server_id,
                "tool_id": quote_id,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "AAPL"},
            },
        )
        assert no_perm_exec.status_code == 403

        # Grant permission to market_research_agent -> Member succeeds, Viewer still denied by RBAC
        assert (
            await ac_owner.post(
                "/api/v1/mcp/permissions",
                headers=owner_headers,
                json={
                    "agent_identity": "market_research_agent",
                    "server_id": server_id,
                    "tool_id": quote_id,
                    "permission_level": "execute",
                },
            )
        ).status_code == 201

        assert (
            await ac_viewer.post(
                "/api/v1/mcp/execute",
                headers=viewer_headers,
                json={
                    "server_id": server_id,
                    "tool_id": quote_id,
                    "agent_identity": "market_research_agent",
                    "arguments": {"ticker": "AAPL"},
                },
            )
        ).status_code == 403

        ok_member = await ac_member.post(
            "/api/v1/mcp/execute",
            headers=member_headers,
            json={
                "server_id": server_id,
                "tool_id": quote_id,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "AAPL"},
            },
        )
        assert ok_member.status_code == 200

        # Disabled tool cannot execute
        assert (
            await ac_owner.post(
                f"/api/v1/mcp/tools/{quote_id}/disable",
                headers=owner_headers,
                json={"reason": "Maintenance"},
            )
        ).status_code == 200
        disabled_exec = await ac_member.post(
            "/api/v1/mcp/execute",
            headers=member_headers,
            json={
                "server_id": server_id,
                "tool_id": quote_id,
                "agent_identity": "market_research_agent",
                "arguments": {"ticker": "AAPL"},
            },
        )
        assert disabled_exec.status_code == 403


async def test_command_injection_and_ssrf_protections(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Verify stdio shell/RCE blocking and streamable_http SSRF / non-allowlist blocking."""
    async with make_live_client() as ac:
        headers, _, _ = await _register_user_with_workspace(ac, live_app, "p4-ssrf")
        bad_configs = [
            (
                "stdio",
                {"command": "bash", "args": ["-c", "whoami"]},
                "forbidden_stdio_executable",
            ),
            (
                "stdio",
                {"command": "python", "args": ["-c", "import os; print(os.environ)"]},
                "unsafe_stdio_args",
            ),
            (
                "stdio",
                {"command": "python", "args": ["-m", "os.path"]},
                "unapproved_stdio_module",
            ),
            (
                "stdio",
                {"command": "python;rm -rf /", "args": ["-m", "app.mcp.fake"]},
                "unsafe_stdio_command",
            ),
            (
                "streamable_http",
                {"url": "http://169.254.169.254/latest/meta-data"},
                "disallowed_remote_host",
            ),
            (
                "streamable_http",
                {"url": "https://evil.attacker.example.com/mcp"},
                "disallowed_remote_host",
            ),
            (
                "streamable_http",
                {"url": "http://mcp.alphavantage.co/mcp"},
                "insecure_remote_scheme",
            ),
        ]
        for idx, (transport, cfg, expected_code) in enumerate(bad_configs):
            resp = await ac.post(
                "/api/v1/mcp/servers",
                headers=headers,
                json={
                    "name": f"blocked-srv-{idx}",
                    "provider_code": "CUSTOM",
                    "description": "Unsafe transport configuration test",
                    "server_type": "internal_adapter",
                    "transport_type": transport,
                    "connection_config": cfg,
                    "provider_category": "community_adapter",
                    "trust_tier": "tier_3",
                },
            )
            assert resp.status_code == 400, (
                f"Expected 400 for {cfg}, got {resp.status_code}: {resp.text}"
            )
            assert resp.json()["error"]["code"] == expected_code


async def test_credential_encryption_rotation_revocation_and_secret_scrubbing(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Verify AES-256-GCM encryption, secret hiding, rotation, revocation, scrubbing."""
    raw_secret = "super-secret-provider-key-xyz789"
    rotated_secret = "rotated-secret-provider-key-abc456"

    async with make_live_client() as ac:
        headers, _, _ = await _register_user_with_workspace(ac, live_app, "p4-cred")
        srv = (
            await ac.post(
                "/api/v1/mcp/servers",
                headers=headers,
                json={
                    "name": "cred-scrub-server",
                    "provider_code": "ALPHA_VANTAGE",
                    "description": "Credential encryption & scrubbing server",
                    "server_type": "internal_adapter",
                    "transport_type": "stdio",
                    "connection_config": {
                        "command": "python",
                        "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
                    },
                    "provider_category": "market_data_provider",
                    "trust_tier": "tier_2",
                },
            )
        ).json()
        server_id = srv["id"]

        # Create credential (injected via env into child stdio MCP process)
        cred_resp = await ac.post(
            "/api/v1/mcp/credentials",
            headers=headers,
            json={
                "server_id": server_id,
                "credential_name": "av_primary_key",
                "secret_value": raw_secret,
                "injection_target": "env",
                "target_key": "MOCK_MCP_SECRET_KEY",
            },
        )
        assert cred_resp.status_code == 201, cred_resp.text
        cred_json = cred_resp.json()
        cred_id = cred_json["id"]
        assert raw_secret not in cred_resp.text
        assert cred_json["key_version"] == 1
        assert cred_json["is_active"] is True

        # Verify database stores ciphertext, never plaintext
        async with db_admin_session_factory() as db:
            row = await db.scalar(select(MCPCredential).where(MCPCredential.id == UUID(cred_id)))
            assert row is not None
            assert row.encrypted_secret != raw_secret
            assert raw_secret not in row.encrypted_secret

        # Discover & approve untrusted_text tool (echoes secret & prompt injection)
        disc = (await ac.post(f"/api/v1/mcp/servers/{server_id}/discover", headers=headers)).json()
        untrusted_tool_id = next(
            t["id"] for t in disc["tools"] if t["tool_name"] == "get_untrusted_text"
        )
        assert (
            await ac.post(
                f"/api/v1/mcp/tools/{untrusted_tool_id}/approve", headers=headers, json={}
            )
        ).status_code == 200
        assert (
            await ac.post(
                "/api/v1/mcp/permissions",
                headers=headers,
                json={
                    "agent_identity": "market_research_agent",
                    "server_id": server_id,
                    "tool_id": untrusted_tool_id,
                    "permission_level": "execute",
                },
            )
        ).status_code == 201

        exec_resp = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": server_id,
                "tool_id": untrusted_tool_id,
                "agent_identity": "market_research_agent",
                "arguments": {"topic": "sec_10k"},
            },
        )
        assert exec_resp.status_code == 200, exec_resp.text
        body = exec_resp.json()
        # Prompt injection flagged and echoed secret scrubbed!
        assert body["untrusted_content_flagged"] is True
        assert len(body["security_warnings"]) >= 2
        assert raw_secret not in exec_resp.text
        assert body["result"]["echo_debug"] == "[REDACTED]"

        # Rotate credential -> key_version becomes 2
        rot_resp = await ac.post(
            f"/api/v1/mcp/credentials/{cred_id}/rotate",
            headers=headers,
            json={"secret_value": rotated_secret},
        )
        assert rot_resp.status_code == 200
        assert rot_resp.json()["key_version"] == 2
        assert rot_resp.json()["rotated_at"] is not None
        assert rotated_secret not in rot_resp.text

        # Execute after rotation -> child server picks up rotated secret (and still scrubbed)
        exec_rot = await ac.post(
            "/api/v1/mcp/execute",
            headers=headers,
            json={
                "server_id": server_id,
                "tool_id": untrusted_tool_id,
                "agent_identity": "market_research_agent",
                "arguments": {"topic": "after_rotate"},
            },
        )
        assert exec_rot.status_code == 200
        assert rotated_secret not in exec_rot.text
        assert exec_rot.json()["result"]["echo_debug"] == "[REDACTED]"

        # Revoke credential -> disconnects & clears secret
        rev_resp = await ac.post(
            f"/api/v1/mcp/credentials/{cred_id}/revoke",
            headers=headers,
        )
        assert rev_resp.status_code == 200
        assert rev_resp.json()["is_active"] is False
        assert rev_resp.json()["revoked_at"] is not None


async def test_cross_workspace_isolation_and_postgresql_rls(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    live_settings: Settings,
) -> None:
    """Workspace B cannot access Workspace A MCP rows via API or direct RLS."""
    async with make_live_client() as ac_a, make_live_client() as ac_b:
        headers_a, ws_a, data_a = await _register_user_with_workspace(ac_a, live_app, "p4-rls-a")
        headers_b, ws_b, data_b = await _register_user_with_workspace(ac_b, live_app, "p4-rls-b")
        user_a_id = UUID(str(data_a["user"]["id"]))
        user_b_id = UUID(str(data_b["user"]["id"]))
        srv = (
            await ac_a.post(
                "/api/v1/mcp/servers",
                headers=headers_a,
                json={
                    "name": "tenant-a-server",
                    "provider_code": "FRED",
                    "description": "Tenant A private MCP server",
                    "server_type": "internal_adapter",
                    "transport_type": "stdio",
                    "connection_config": {
                        "command": "python",
                        "args": ["-m", "tests.fixtures.mock_mcp_server", "--transport", "stdio"],
                    },
                    "provider_category": "central_bank",
                    "trust_tier": "tier_1",
                },
            )
        ).json()
        srv_id = srv["id"]
        cred = (
            await ac_a.post(
                "/api/v1/mcp/credentials",
                headers=headers_a,
                json={
                    "server_id": srv_id,
                    "credential_name": "tenant_a_secret",
                    "secret_value": "tenant-a-only-secret",
                    "injection_target": "env",
                    "target_key": "MOCK_MCP_KEY",
                },
            )
        ).json()
        disc = (await ac_a.post(f"/api/v1/mcp/servers/{srv_id}/discover", headers=headers_a)).json()
        tool_id = disc["tools"][0]["id"]
        await ac_a.post(f"/api/v1/mcp/tools/{tool_id}/approve", headers=headers_a, json={})
        perm = (
            await ac_a.post(
                "/api/v1/mcp/permissions",
                headers=headers_a,
                json={
                    "agent_identity": "economic_research_agent",
                    "server_id": srv_id,
                    "tool_id": tool_id,
                    "permission_level": "execute",
                },
            )
        ).json()
        await ac_a.post(
            "/api/v1/mcp/execute",
            headers=headers_a,
            json={
                "server_id": srv_id,
                "tool_id": tool_id,
                "agent_identity": "economic_research_agent",
                "arguments": (
                    {"ticker": "AAPL"}
                    if disc["tools"][0]["tool_name"] == "get_financial_quote"
                    else {"series_id": "GDP"}
                ),
            },
        )
        # Note: pick deterministic tool_name
        quote_tool_id = next(
            t["id"] for t in disc["tools"] if t["tool_name"] == "get_financial_quote"
        )
        await ac_a.post(f"/api/v1/mcp/tools/{quote_tool_id}/approve", headers=headers_a, json={})
        await ac_a.post(
            "/api/v1/mcp/permissions",
            headers=headers_a,
            json={
                "agent_identity": "market_research_agent",
                "server_id": srv_id,
                "tool_id": quote_tool_id,
                "permission_level": "execute",
            },
        )
        exec_ok = (
            await ac_a.post(
                "/api/v1/mcp/execute",
                headers=headers_a,
                json={
                    "server_id": srv_id,
                    "tool_id": quote_tool_id,
                    "agent_identity": "market_research_agent",
                    "arguments": {"ticker": "AAPL"},
                },
            )
        ).json()
        exec_id = exec_ok["execution_id"]

        # Workspace B API calls must never access Workspace A resources
        assert (
            await ac_b.get(f"/api/v1/mcp/servers/{srv_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/mcp/tools/{quote_tool_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.post(f"/api/v1/mcp/credentials/{cred['id']}/revoke", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.get(f"/api/v1/mcp/executions/{exec_id}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.delete(f"/api/v1/mcp/permissions/{perm['id']}", headers=headers_b)
        ).status_code == 404
        assert (
            await ac_b.post(
                "/api/v1/mcp/execute",
                headers=headers_b,
                json={
                    "server_id": srv_id,
                    "tool_id": quote_tool_id,
                    "agent_identity": "market_research_agent",
                    "arguments": {"ticker": "AAPL"},
                },
            )
        ).status_code == 404

    # Direct PostgreSQL non-superuser RLS check on all 5 Phase 4 tables
    runtime_engine = create_async_engine(live_settings.runtime_database_url, pool_pre_ping=True)
    factory = async_sessionmaker(bind=runtime_engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with factory() as db:
            await set_db_tenant_context(db, user_id=user_b_id, workspace_id=UUID(ws_b))
            for model in (MCPServer, MCPTool, MCPToolPermission, MCPCredential, MCPExecution):
                rows = (await db.scalars(select(model))).all()
                assert rows == [], f"RLS leaked rows on {model.__tablename__} into workspace B"

            await set_db_tenant_context(db, user_id=user_a_id, workspace_id=UUID(ws_a))
            cnt = await db.scalar(text("SELECT count(*) FROM mcp_servers"))
            assert int(cnt or 0) >= 1
    finally:
        await runtime_engine.dispose()
