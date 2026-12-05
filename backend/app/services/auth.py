"""Authentication and session lifecycle service."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.errors import AppException
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_refresh_token,
    normalize_email,
    password_needs_rehash,
    verify_password,
)
from app.db.session import set_db_tenant_context
from app.models.session import UserSession
from app.models.user import User
from app.services.audit import add_audit_event, record_standalone_audit_event


@dataclass(frozen=True, slots=True)
class IssuedAuthTokens:
    """Bundle returned upon successful registration, login, or refresh."""

    user: User
    session: UserSession
    access_token: str
    refresh_token: str
    csrf_token: str


def _create_session_tokens(
    *,
    user: User,
    settings: Settings,
    user_agent: str | None,
    ip_address: str | None,
) -> tuple[UserSession, str, str, str]:
    now = datetime.now(tz=UTC)
    raw_refresh = generate_opaque_token()
    session = UserSession(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh, settings),
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        last_activity_at=now,
        user_agent=user_agent[:512] if user_agent else None,
        ip_address=ip_address[:64] if ip_address else None,
    )
    return session, raw_refresh, generate_opaque_token(), now.isoformat()


async def register_user(
    db: AsyncSession,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    full_name: str,
    email: str,
    password: str,
    request_id: str | None,
    user_agent: str | None,
    ip_address: str | None,
) -> IssuedAuthTokens:
    """Register a new user account and open an initial authenticated session."""
    normalized = normalize_email(email)
    existing = await db.scalar(select(User).where(User.email == normalized))
    if existing is not None:
        await record_standalone_audit_event(
            session_factory,
            action="auth.register.failed",
            outcome="failure",
            resource_type="user",
            request_id=request_id,
            metadata={"reason": "duplicate_email"},
        )
        raise AppException(
            "An account with this email already exists",
            status_code=status.HTTP_409_CONFLICT,
            code="email_already_registered",
        )

    user = User(
        full_name=full_name,
        email=normalized,
        password_hash=hash_password(password),
        status="active",
        email_verified=False,
        last_login_at=datetime.now(tz=UTC),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise AppException(
            "An account with this email already exists",
            status_code=status.HTTP_409_CONFLICT,
            code="email_already_registered",
        ) from exc

    user_session, raw_refresh, csrf_token, _ = _create_session_tokens(
        user=user,
        settings=settings,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await set_db_tenant_context(db, user_id=user.id, workspace_id=None)
    db.add(user_session)
    await db.flush()

    access_token = create_access_token(
        user_id=user.id,
        session_id=user_session.id,
        settings=settings,
    )
    add_audit_event(
        db,
        action="auth.register.success",
        outcome="success",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
        request_id=request_id,
        metadata={"session_id": str(user_session.id)},
    )
    await db.commit()
    await db.refresh(user)
    await db.refresh(user_session)

    return IssuedAuthTokens(
        user=user,
        session=user_session,
        access_token=access_token,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
    )


async def login_user(
    db: AsyncSession,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    email: str,
    password: str,
    request_id: str | None,
    user_agent: str | None,
    ip_address: str | None,
) -> IssuedAuthTokens:
    """Authenticate credentials, verify account status, and issue session tokens."""
    normalized = normalize_email(email)
    user = await db.scalar(select(User).where(User.email == normalized))

    if user is None or not verify_password(password, user.password_hash):
        await record_standalone_audit_event(
            session_factory,
            action="auth.login.failed",
            outcome="failure",
            actor_user_id=user.id if user else None,
            resource_type="user",
            resource_id=str(user.id) if user else None,
            request_id=request_id,
            metadata={"reason": "invalid_credentials"},
        )
        raise AppException(
            "Invalid email or password",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_credentials",
        )

    if user.status != "active":
        await record_standalone_audit_event(
            session_factory,
            action="auth.login.failed",
            outcome="denied",
            actor_user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            request_id=request_id,
            metadata={"reason": "account_disabled"},
        )
        raise AppException(
            "Account is disabled",
            status_code=status.HTTP_403_FORBIDDEN,
            code="account_disabled",
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    now = datetime.now(tz=UTC)
    user.last_login_at = now
    await set_db_tenant_context(db, user_id=user.id, workspace_id=None)

    user_session, raw_refresh, csrf_token, _ = _create_session_tokens(
        user=user,
        settings=settings,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await set_db_tenant_context(db, user_id=user.id, workspace_id=None)
    db.add(user_session)
    await db.flush()

    access_token = create_access_token(
        user_id=user.id,
        session_id=user_session.id,
        settings=settings,
    )
    add_audit_event(
        db,
        action="auth.login.success",
        outcome="success",
        actor_user_id=user.id,
        resource_type="session",
        resource_id=str(user_session.id),
        request_id=request_id,
    )
    await db.commit()
    await db.refresh(user)
    await db.refresh(user_session)

    return IssuedAuthTokens(
        user=user,
        session=user_session,
        access_token=access_token,
        refresh_token=raw_refresh,
        csrf_token=csrf_token,
    )


async def refresh_session(
    db: AsyncSession,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    raw_refresh_token: str,
    request_id: str | None,
) -> IssuedAuthTokens:
    """Validate and rotate an active refresh session, issuing a new access JWT."""
    token_digest = hash_refresh_token(raw_refresh_token, settings)
    user_session = await db.scalar(
        select(UserSession).where(UserSession.token_hash == token_digest)
    )
    now = datetime.now(tz=UTC)

    if (
        user_session is None
        or user_session.revoked_at is not None
        or user_session.expires_at <= now
    ):
        await record_standalone_audit_event(
            session_factory,
            action="auth.refresh.failed",
            outcome="failure",
            actor_user_id=user_session.user_id if user_session else None,
            resource_type="session",
            resource_id=str(user_session.id) if user_session else None,
            request_id=request_id,
            metadata={"reason": "invalid_or_expired_session"},
        )
        raise AppException(
            "Session is invalid or expired",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_session",
        )

    user = await db.scalar(select(User).where(User.id == user_session.user_id))
    if user is None or user.status != "active":
        user_session.revoked_at = now
        await db.commit()
        await record_standalone_audit_event(
            session_factory,
            action="auth.refresh.failed",
            outcome="denied",
            actor_user_id=user.id if user else None,
            resource_type="session",
            resource_id=str(user_session.id),
            request_id=request_id,
            metadata={"reason": "account_disabled"},
        )
        raise AppException(
            "Account is disabled",
            status_code=status.HTTP_403_FORBIDDEN,
            code="account_disabled",
        )

    # Rotate refresh token on every refresh to limit replay exposure.
    await set_db_tenant_context(db, user_id=user.id, workspace_id=None)
    new_refresh_token = generate_opaque_token()
    user_session.token_hash = hash_refresh_token(new_refresh_token, settings)
    user_session.last_activity_at = now
    user_session.expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    access_token = create_access_token(
        user_id=user.id,
        session_id=user_session.id,
        settings=settings,
    )
    csrf_token = generate_opaque_token()

    add_audit_event(
        db,
        action="auth.refresh.success",
        outcome="success",
        actor_user_id=user.id,
        resource_type="session",
        resource_id=str(user_session.id),
        request_id=request_id,
    )
    await db.commit()

    return IssuedAuthTokens(
        user=user,
        session=user_session,
        access_token=access_token,
        refresh_token=new_refresh_token,
        csrf_token=csrf_token,
    )


async def logout_user_session(
    db: AsyncSession,
    *,
    user: User,
    user_session: UserSession,
    request_id: str | None,
) -> None:
    """Revoke the caller's active session."""
    if user_session.revoked_at is None:
        user_session.revoked_at = datetime.now(tz=UTC)
    add_audit_event(
        db,
        action="auth.logout.success",
        outcome="success",
        actor_user_id=user.id,
        resource_type="session",
        resource_id=str(user_session.id),
        request_id=request_id,
    )
    await db.commit()


async def change_user_password(
    db: AsyncSession,
    *,
    session_factory: async_sessionmaker[AsyncSession],
    user: User,
    current_password: str,
    new_password: str,
    request_id: str | None,
) -> int:
    """Verify current password, update hash, and revoke all active sessions for the user."""
    if not verify_password(current_password, user.password_hash):
        await record_standalone_audit_event(
            session_factory,
            action="auth.password_change.failed",
            outcome="failure",
            actor_user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            request_id=request_id,
            metadata={"reason": "invalid_current_password"},
        )
        raise AppException(
            "Current password is incorrect",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_credentials",
        )

    now = datetime.now(tz=UTC)
    user.password_hash = hash_password(new_password)

    result = await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    revoked_count = int(result.rowcount or 0)

    add_audit_event(
        db,
        action="auth.password_change.success",
        outcome="success",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
        request_id=request_id,
        metadata={"revoked_sessions": revoked_count},
    )
    await db.commit()
    return revoked_count


async def revoke_all_user_sessions(
    db: AsyncSession,
    *,
    user_id: UUID,
    actor_user_id: UUID,
    request_id: str | None,
) -> int:
    """Revoke all active sessions for a user (for administrative or security workflows)."""
    now = datetime.now(tz=UTC)
    result = await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    revoked_count = int(result.rowcount or 0)
    add_audit_event(
        db,
        action="auth.sessions_revoked",
        outcome="success",
        actor_user_id=actor_user_id,
        resource_type="user",
        resource_id=str(user_id),
        request_id=request_id,
        metadata={"revoked_sessions": revoked_count},
    )
    await db.commit()
    return revoked_count
