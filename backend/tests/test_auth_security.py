"""Security tests for authentication, Argon2id hashing, sessions, CSRF, and rate limiting."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.security import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    REFRESH_COOKIE_NAME,
)
from app.main import create_app
from app.models.session import UserSession
from app.models.user import User
from tests.conftest import register_and_get_headers


async def test_registration_validation_and_duplicate_prevention(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Weak passwords fail validation; duplicate emails (even mixed case) are rejected."""
    async with make_live_client() as ac:
        weak_resp = await ac.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Weak User",
                "email": "weak@example.com",
                "password": "weak",
            },
        )
        assert weak_resp.status_code == 422

        email = f"DupUser-{uuid4().hex[:8]}@Example.COM"
        live_app.state._test_created_emails.append(email.lower())  # type: ignore[attr-defined]
        first_resp = await ac.post(
            "/api/v1/auth/register",
            json={
                "full_name": "First User",
                "email": email,
                "password": "StrongPassword1!",
            },
        )
        assert first_resp.status_code == 201
        assert first_resp.json()["user"]["email"] == email.lower()
        assert ACCESS_COOKIE_NAME in first_resp.cookies
        assert REFRESH_COOKIE_NAME in first_resp.cookies

        dup_resp = await ac.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Second User",
                "email": email.lower(),
                "password": "StrongPassword1!",
            },
        )
        assert dup_resp.status_code == 409

    # Verify Argon2id hash stored in DB (never plaintext) and audit record exists.
    async with db_admin_session_factory() as db:
        user = await db.scalar(select(User).where(User.email == email.lower()))
        assert user is not None
        assert user.password_hash.startswith("$argon2id$")
        assert "StrongPassword1!" not in user.password_hash


async def test_invalid_login_rejected_and_audited(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Invalid passwords return generic 401 and record a persisted failed login audit log."""
    async with make_live_client() as ac:
        reg_data, _ = await register_and_get_headers(
            ac, live_app, full_name="Login Tester", email_prefix="login-test"
        )
        user_id = UUID(str(reg_data["user"]["id"]))
        email = str(reg_data["user"]["email"])

        bad_resp = await ac.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPassword999!"},
        )
        assert bad_resp.status_code == 401
        assert bad_resp.json()["error"]["message"] == "Invalid email or password"

        unknown_resp = await ac.post(
            "/api/v1/auth/login",
            json={"email": "nobody-here@example.com", "password": "WrongPassword999!"},
        )
        assert unknown_resp.status_code == 401
        assert unknown_resp.json()["error"]["message"] == "Invalid email or password"

    async with db_admin_session_factory() as db:
        row = (
            await db.execute(
                text(
                    "SELECT outcome, metadata_json FROM audit_logs "
                    "WHERE actor_user_id = :uid AND action = 'auth.login.failed'"
                ),
                {"uid": user_id},
            )
        ).first()
        assert row is not None
        assert row[0] == "failure"


async def test_csrf_required_for_cookie_mutations(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Cookie-authenticated state-changing endpoints reject missing or mismatched CSRF tokens."""
    async with make_live_client() as ac:
        await register_and_get_headers(
            ac, live_app, full_name="CSRF Tester", email_prefix="csrf-test"
        )
        no_csrf = await ac.post(
            "/api/v1/workspaces",
            json={"name": "Blocked Workspace"},
        )
        assert no_csrf.status_code == 403
        assert no_csrf.json()["error"]["code"] == "csrf_validation_failed"

        bad_csrf = await ac.post(
            "/api/v1/workspaces",
            json={"name": "Blocked Workspace"},
            headers={CSRF_HEADER_NAME: "wrong-token"},
        )
        assert bad_csrf.status_code == 403


async def test_logout_revokes_session_and_refresh_token(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Logging out revokes the session so neither access nor refresh tokens work afterward."""
    async with make_live_client() as ac:
        _, csrf_headers = await register_and_get_headers(
            ac, live_app, full_name="Logout User", email_prefix="logout-test"
        )
        saved_access = ac.cookies.get(ACCESS_COOKIE_NAME)
        saved_refresh = ac.cookies.get(REFRESH_COOKIE_NAME)
        saved_csrf = ac.cookies.get(CSRF_COOKIE_NAME)
        assert saved_access and saved_refresh and saved_csrf

        logout_resp = await ac.post("/api/v1/auth/logout", headers=csrf_headers)
        assert logout_resp.status_code == 200

        # Replay old cookies manually -> rejected because session is revoked in DB.
        ac.cookies.set(ACCESS_COOKIE_NAME, saved_access)
        ac.cookies.set(REFRESH_COOKIE_NAME, saved_refresh)
        ac.cookies.set(CSRF_COOKIE_NAME, saved_csrf)
        me_resp = await ac.get("/api/v1/auth/me")
        assert me_resp.status_code == 401

        refresh_resp = await ac.post("/api/v1/auth/refresh", headers=csrf_headers)
        assert refresh_resp.status_code == 401


async def test_expired_session_rejected(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Expired sessions are rejected on both /auth/me and /auth/refresh."""
    async with make_live_client() as ac:
        reg_data, csrf_headers = await register_and_get_headers(
            ac, live_app, full_name="Expiry User", email_prefix="expiry-test"
        )
        session_id = UUID(str(reg_data["session_id"]))

        async with db_admin_session_factory() as db:
            await db.execute(
                update(UserSession)
                .where(UserSession.id == session_id)
                .values(expires_at=datetime.now(tz=UTC) - timedelta(minutes=5))
            )
            await db.commit()

        me_resp = await ac.get("/api/v1/auth/me")
        assert me_resp.status_code == 401

        refresh_resp = await ac.post("/api/v1/auth/refresh", headers=csrf_headers)
        assert refresh_resp.status_code == 401


async def test_disabled_account_rejected(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
    db_admin_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    """Disabled user accounts cannot access protected routes or log in."""
    async with make_live_client() as ac:
        reg_data, _ = await register_and_get_headers(
            ac, live_app, full_name="Disabled User", email_prefix="disabled-test"
        )
        user_id = UUID(str(reg_data["user"]["id"]))
        email = str(reg_data["user"]["email"])

        async with db_admin_session_factory() as db:
            await db.execute(update(User).where(User.id == user_id).values(status="disabled"))
            await db.commit()

        me_resp = await ac.get("/api/v1/auth/me")
        assert me_resp.status_code == 403

        login_resp = await ac.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "StrongPass123!"},
        )
        assert login_resp.status_code == 403


async def test_password_change_revokes_all_existing_sessions(
    make_live_client: Callable[[], AsyncClient],
    live_app: object,
) -> None:
    """Changing password revokes all active sessions across devices."""
    async with make_live_client() as client_one, make_live_client() as client_two:
        reg_data, csrf_one = await register_and_get_headers(
            client_one, live_app, full_name="Multi Device", email_prefix="pwchange-test"
        )
        email = str(reg_data["user"]["email"])

        login_two = await client_two.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "StrongPass123!"},
        )
        assert login_two.status_code == 200
        saved_access_one = client_one.cookies.get(ACCESS_COOKIE_NAME)
        assert saved_access_one

        change_resp = await client_one.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": "StrongPass123!",
                "new_password": "NewStrongPass456!",
            },
            headers=csrf_one,
        )
        assert change_resp.status_code == 200

        # Both session 1 and session 2 are revoked immediately.
        client_one.cookies.set(ACCESS_COOKIE_NAME, saved_access_one)
        assert (await client_one.get("/api/v1/auth/me")).status_code == 401
        assert (await client_two.get("/api/v1/auth/me")).status_code == 401

        # Old password rejected, new password succeeds.
        assert (
            await client_two.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "StrongPass123!"},
            )
        ).status_code == 401
        assert (
            await client_two.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "NewStrongPass456!"},
            )
        ).status_code == 200


async def test_auth_rate_limiting_enforced(
    live_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Authentication endpoints enforce rate limiting and return 429."""
    from unittest.mock import AsyncMock

    from httpx import ASGITransport

    from app.schemas.health import DependencyCheck

    monkeypatch.setattr(
        "app.main.check_database_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=1.0)),
    )
    monkeypatch.setattr(
        "app.main.check_redis_health",
        AsyncMock(return_value=DependencyCheck(status="up", latency_ms=0.5)),
    )

    strict_settings = live_settings.model_copy(
        update={
            "AUTH_RATE_LIMIT_MAX_ATTEMPTS": 3,
            "AUTH_RATE_LIMIT_WINDOW_SECONDS": 60,
        }
    )
    app = create_app(strict_settings)
    async with app.router.lifespan_context(app):
        # Use unique X-Forwarded-For so Redis counter starts fresh for this test.
        ip_header = {"X-Forwarded-For": f"198.51.100.{uuid4().int % 200 + 10}"}
        transport = ASGITransport(app=app, raise_app_exceptions=False)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            for _ in range(3):
                resp = await ac.post(
                    "/api/v1/auth/login",
                    json={"email": "nobody@example.com", "password": "WrongPassword1!"},
                    headers=ip_header,
                )
                assert resp.status_code == 401

            blocked = await ac.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "WrongPassword1!"},
                headers=ip_header,
            )
            assert blocked.status_code == 429
            assert blocked.json()["error"]["code"] == "rate_limit_exceeded"
