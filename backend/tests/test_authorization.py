"""Security tests for RBAC, workspace permissions, membership rules, and ownership transfer."""

from collections.abc import Callable
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from tests.conftest import register_and_get_headers


async def test_unauthenticated_access_rejected(
    make_live_client: Callable[[], AsyncClient],
) -> None:
    """Protected auth and workspace endpoints reject unauthenticated requests with 401."""
    async with make_live_client() as ac:
        assert (await ac.get("/api/v1/auth/me")).status_code == 401
        assert (await ac.get("/api/v1/workspaces")).status_code == 401
        assert (
            await ac.post("/api/v1/workspaces", json={"name": "Unauthorized"})
        ).status_code == 401


async def test_rbac_role_permissions_and_membership_guards(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Verify Owner/Admin/Member/Viewer permissions, self-elevation block, and owner guards."""
    async with (
        make_live_client() as owner_client,
        make_live_client() as admin_client,
        make_live_client() as member_client,
        make_live_client() as viewer_client,
    ):
        owner_reg, owner_csrf = await register_and_get_headers(
            owner_client, live_app, full_name="Owner User", email_prefix="rbac-owner"
        )
        admin_reg, admin_csrf = await register_and_get_headers(
            admin_client, live_app, full_name="Admin User", email_prefix="rbac-admin"
        )
        member_reg, member_csrf = await register_and_get_headers(
            member_client, live_app, full_name="Member User", email_prefix="rbac-member"
        )
        viewer_reg, viewer_csrf = await register_and_get_headers(
            viewer_client, live_app, full_name="Viewer User", email_prefix="rbac-viewer"
        )

        owner_id = str(owner_reg["user"]["id"])
        admin_id = str(admin_reg["user"]["id"])
        member_id = str(member_reg["user"]["id"])

        # Owner creates workspace.
        ws_resp = await owner_client.post(
            "/api/v1/workspaces",
            json={"name": "Alpha Fund", "description": "Core desk"},
            headers=owner_csrf,
        )
        assert ws_resp.status_code == 201
        ws_id = str(ws_resp.json()["id"])

        # Owner adds Admin, Member, Viewer.
        for email, role in (
            (admin_reg["user"]["email"], "admin"),
            (member_reg["user"]["email"], "member"),
            (viewer_reg["user"]["email"], "viewer"),
        ):
            add_resp = await owner_client.post(
                f"/api/v1/workspaces/{ws_id}/members",
                json={"email": email, "role": role},
                headers=owner_csrf,
            )
            assert add_resp.status_code == 201

        # Viewer cannot perform administrative operations.
        assert (
            await viewer_client.patch(
                f"/api/v1/workspaces/{ws_id}",
                json={"name": "Viewer Hacked"},
                headers=viewer_csrf,
            )
        ).status_code == 403
        assert (
            await viewer_client.post(
                f"/api/v1/workspaces/{ws_id}/members",
                json={"email": "someone@example.com", "role": "viewer"},
                headers=viewer_csrf,
            )
        ).status_code == 403
        assert (
            await viewer_client.delete(f"/api/v1/workspaces/{ws_id}", headers=viewer_csrf)
        ).status_code == 403

        # Member cannot change their own role or update workspace.
        assert (
            await member_client.patch(
                f"/api/v1/workspaces/{ws_id}/members/{member_id}",
                json={"role": "admin"},
                headers=member_csrf,
            )
        ).status_code == 403
        assert (
            await member_client.patch(
                f"/api/v1/workspaces/{ws_id}",
                json={"name": "Member Edit"},
                headers=member_csrf,
            )
        ).status_code == 403

        # Admin can update workspace settings and manage non-owner roles,
        # but CANNOT modify owner, transfer ownership, or delete workspace.
        admin_patch = await admin_client.patch(
            f"/api/v1/workspaces/{ws_id}",
            json={"name": "Alpha Fund Updated"},
            headers=admin_csrf,
        )
        assert admin_patch.status_code == 200
        assert admin_patch.json()["name"] == "Alpha Fund Updated"

        assert (
            await admin_client.patch(
                f"/api/v1/workspaces/{ws_id}/members/{admin_id}",
                json={"role": "viewer"},
                headers=admin_csrf,
            )
        ).status_code == 403  # Admin cannot change own role
        assert (
            await admin_client.patch(
                f"/api/v1/workspaces/{ws_id}/members/{owner_id}",
                json={"role": "viewer"},
                headers=admin_csrf,
            )
        ).status_code == 403
        assert (
            await admin_client.post(
                f"/api/v1/workspaces/{ws_id}/transfer-ownership",
                json={"new_owner_user_id": admin_id},
                headers=admin_csrf,
            )
        ).status_code == 403
        assert (
            await admin_client.delete(f"/api/v1/workspaces/{ws_id}", headers=admin_csrf)
        ).status_code == 403

        # Final owner cannot be removed.
        final_owner_del = await owner_client.delete(
            f"/api/v1/workspaces/{ws_id}/members/{owner_id}",
            headers=owner_csrf,
        )
        assert final_owner_del.status_code == 409

        # Non-owner member can leave workspace voluntarily.
        leave_resp = await member_client.delete(
            f"/api/v1/workspaces/{ws_id}/members/{member_id}",
            headers=member_csrf,
        )
        assert leave_resp.status_code == 200
        assert (await member_client.get(f"/api/v1/workspaces/{ws_id}")).status_code == 403

        # Owner transfers ownership to Admin; previous owner becomes Admin.
        transfer_resp = await owner_client.post(
            f"/api/v1/workspaces/{ws_id}/transfer-ownership",
            json={"new_owner_user_id": admin_id},
            headers=owner_csrf,
        )
        assert transfer_resp.status_code == 200
        assert transfer_resp.json()["owner_id"] == admin_id
        assert transfer_resp.json()["current_user_role"] == "admin"

        # New Owner can deactivate the workspace; former Owner cannot.
        assert (
            await owner_client.delete(f"/api/v1/workspaces/{ws_id}", headers=owner_csrf)
        ).status_code == 403
        assert (
            await admin_client.delete(f"/api/v1/workspaces/{ws_id}", headers=admin_csrf)
        ).status_code == 200

    # Verify audit records exist for ownership transfer, permission denials, and deactivation.
    async with db_admin_session_factory() as db:
        actions = (
            await db.execute(
                text("SELECT action, outcome FROM audit_logs WHERE workspace_id = :wid"),
                {"wid": UUID(ws_id)},
            )
        ).all()
        action_pairs = {(row[0], row[1]) for row in actions}
        assert ("workspace.created", "success") in action_pairs
        assert ("workspace.ownership_transferred", "success") in action_pairs
        assert ("workspace.deactivated", "success") in action_pairs
        assert ("authz.permission_denied", "denied") in action_pairs
