"""Tenant isolation and PostgreSQL Row-Level Security (RLS) enforcement tests."""

from collections.abc import Callable
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.db.session import set_db_tenant_context
from tests.conftest import register_and_get_headers


async def test_cross_tenant_api_isolation(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """User A cannot read, modify, or enumerate User B's workspace or memberships."""
    async with make_live_client() as client_a, make_live_client() as client_b:
        _, csrf_a = await register_and_get_headers(
            client_a, live_app, full_name="Tenant A", email_prefix="tenant-a"
        )
        user_b_reg, csrf_b = await register_and_get_headers(
            client_b, live_app, full_name="Tenant B", email_prefix="tenant-b"
        )
        user_b_id = str(user_b_reg["user"]["id"])

        ws_a_resp = await client_a.post(
            "/api/v1/workspaces",
            json={"name": "Workspace A"},
            headers=csrf_a,
        )
        ws_b_resp = await client_b.post(
            "/api/v1/workspaces",
            json={"name": "Workspace B"},
            headers=csrf_b,
        )
        assert ws_a_resp.status_code == 201
        assert ws_b_resp.status_code == 201
        ws_a_id = str(ws_a_resp.json()["id"])
        ws_b_id = str(ws_b_resp.json()["id"])

        # Listing workspaces only returns each user's own workspace.
        list_a = await client_a.get("/api/v1/workspaces")
        assert [w["id"] for w in list_a.json()] == [ws_a_id]

        # User A cannot read, update, delete, or manage members in Workspace B.
        assert (await client_a.get(f"/api/v1/workspaces/{ws_b_id}")).status_code == 403
        assert (
            await client_a.patch(
                f"/api/v1/workspaces/{ws_b_id}",
                json={"name": "Hijacked"},
                headers=csrf_a,
            )
        ).status_code == 403
        assert (
            await client_a.delete(f"/api/v1/workspaces/{ws_b_id}", headers=csrf_a)
        ).status_code == 403
        assert (await client_a.get(f"/api/v1/workspaces/{ws_b_id}/members")).status_code == 403
        assert (
            await client_a.post(
                f"/api/v1/workspaces/{ws_b_id}/members",
                json={"email": user_b_reg["user"]["email"], "role": "admin"},
                headers=csrf_a,
            )
        ).status_code == 403
        assert (
            await client_a.delete(
                f"/api/v1/workspaces/{ws_b_id}/members/{user_b_id}",
                headers=csrf_a,
            )
        ).status_code == 403

        # Random guessed UUID returns the same 403 response to prevent workspace enumeration.
        guessed_resp = await client_a.get(f"/api/v1/workspaces/{uuid4()}")
        assert guessed_resp.status_code == 403
        assert guessed_resp.json()["error"]["code"] == "workspace_access_denied"


async def test_postgresql_rls_enforcement_and_pool_context_isolation(
    live_settings: Settings,
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Verify non-superuser RLS blocks cross-tenant DB access and prevents pool leakage."""
    async with make_live_client() as client_a, make_live_client() as client_b:
        user_a_reg, csrf_a = await register_and_get_headers(
            client_a, live_app, full_name="RLS User A", email_prefix="rls-a"
        )
        user_b_reg, csrf_b = await register_and_get_headers(
            client_b, live_app, full_name="RLS User B", email_prefix="rls-b"
        )
        user_a_id = UUID(str(user_a_reg["user"]["id"]))
        user_b_id = UUID(str(user_b_reg["user"]["id"]))

        ws_a_id = UUID(
            str(
                (
                    await client_a.post(
                        "/api/v1/workspaces", json={"name": "RLS Desk A"}, headers=csrf_a
                    )
                ).json()["id"]
            )
        )
        ws_b_id = UUID(
            str(
                (
                    await client_b.post(
                        "/api/v1/workspaces", json={"name": "RLS Desk B"}, headers=csrf_b
                    )
                ).json()["id"]
            )
        )

    # Connect using the runtime non-superuser role with a pooled size=1 engine
    # to explicitly test both RLS and connection-pool reuse isolation.
    runtime_engine = create_async_engine(
        live_settings.runtime_database_url,
        pool_size=1,
        max_overflow=0,
    )
    runtime_factory = async_sessionmaker(bind=runtime_engine, class_=AsyncSession)

    try:
        # 1. Confirm runtime DB role is non-superuser and NOBYPASSRLS.
        async with runtime_factory() as db:
            role_row = (
                await db.execute(
                    text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
                )
            ).one()
            assert role_row[0] is False
            assert role_row[1] is False

        # 2. Without tenant context, unscoped queries return 0 rows for workspaces & memberships.
        async with runtime_factory() as db:
            ws_rows = (await db.execute(text("SELECT id FROM workspaces"))).all()
            mem_rows = (await db.execute(text("SELECT id FROM workspace_memberships"))).all()
            assert ws_rows == []
            assert mem_rows == []

        # 3. With User A / Workspace A context, unscoped SELECT sees ONLY Workspace A.
        async with runtime_factory() as db:
            await set_db_tenant_context(db, user_id=user_a_id, workspace_id=ws_a_id)
            ws_rows = (await db.execute(text("SELECT id FROM workspaces"))).all()
            mem_rows = (
                await db.execute(text("SELECT workspace_id FROM workspace_memberships"))
            ).all()
            assert {row[0] for row in ws_rows} == {ws_a_id}
            assert {row[0] for row in mem_rows} == {ws_a_id}

            # Spoofed INSERT for User B while scoped as User A must be rejected by RLS.
            with pytest.raises(DBAPIError):
                await db.execute(
                    text(
                        "INSERT INTO workspaces (id, name, slug, owner_id, status) "
                        "VALUES (:id, 'Spoofed', :slug, :owner_id, 'active')"
                    ),
                    {
                        "id": uuid4(),
                        "slug": f"spoofed-{uuid4().hex[:8]}",
                        "owner_id": user_b_id,
                    },
                )
            await db.rollback()

        # 4. Connection pool reuse check (pool_size=1 guarantees the exact same DB connection):
        #    transaction-scoped SET LOCAL must NOT leak into the next pooled session.
        async with runtime_factory() as db:
            ctx_wid = await db.scalar(
                text("SELECT NULLIF(current_setting('app.current_workspace_id', true), '')")
            )
            assert ctx_wid is None
            ws_rows_after = (await db.execute(text("SELECT id FROM workspaces"))).all()
            assert ws_rows_after == []

        # 5. Audit logs cannot be modified or deleted by the runtime application DB role.
        async with runtime_factory() as db:
            await set_db_tenant_context(db, user_id=user_a_id, workspace_id=ws_a_id)
            with pytest.raises(DBAPIError):
                await db.execute(
                    text("UPDATE audit_logs SET outcome = 'success' WHERE workspace_id = :wid"),
                    {"wid": ws_a_id},
                )
            await db.rollback()

            with pytest.raises(DBAPIError):
                await db.execute(
                    text("DELETE FROM audit_logs WHERE workspace_id = :wid"),
                    {"wid": ws_a_id},
                )
            await db.rollback()

        # 6. Audit logs for Workspace B are invisible inside Workspace A's RLS context.
        async with runtime_factory() as db:
            await set_db_tenant_context(db, user_id=user_a_id, workspace_id=ws_a_id)
            leaked_audits = (
                await db.execute(
                    text("SELECT id FROM audit_logs WHERE workspace_id = :wid"),
                    {"wid": ws_b_id},
                )
            ).all()
            assert leaked_audits == []

    finally:
        await runtime_engine.dispose()
        # Ensure variable referenced cleanly for linter.
        assert db_admin_session_factory is not None
