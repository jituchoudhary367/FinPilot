"""Centralized authentication, CSRF, workspace context, and RBAC dependencies."""

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppException
from app.core.permissions import Permission, WorkspaceRole, has_permission
from app.core.security import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    constant_time_equals,
    decode_access_token,
)
from app.db.session import get_db_session, set_db_tenant_context
from app.models.membership import WorkspaceMembership
from app.models.session import UserSession
from app.models.user import User
from app.models.workspace import Workspace
from app.services.audit import record_standalone_audit_event

_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Authenticated user and active session context."""

    user: User
    session: UserSession
    auth_via_cookie: bool


@dataclass(frozen=True, slots=True)
class WorkspaceContext:
    """Authorized workspace, caller membership, and effective role."""

    user: User
    session: UserSession
    workspace: Workspace
    membership: WorkspaceMembership
    role: WorkspaceRole
    auth_via_cookie: bool


def _get_request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _extract_access_token(request: Request) -> tuple[str, bool]:
    auth_header = request.headers.get("Authorization")
    if auth_header:
        scheme, _, token = auth_header.partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            return token.strip(), False
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token, True
    raise AppException(
        "Authentication required",
        status_code=status.HTTP_401_UNAUTHORIZED,
        code="not_authenticated",
    )


def validate_csrf_headers(request: Request) -> bool:
    """Verify the double-submit CSRF cookie and header match in constant time."""
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
    csrf_header = request.headers.get(CSRF_HEADER_NAME)
    if not csrf_cookie or not csrf_header:
        return False
    return constant_time_equals(csrf_cookie, csrf_header)


async def get_auth_context(
    request: Request,
    db: AsyncSession = Depends(get_db_session),
) -> AuthContext:
    """Authenticate the request, validate the session and user status, and bind user RLS context."""
    settings: Settings = request.app.state.settings
    token, auth_via_cookie = _extract_access_token(request)
    payload = decode_access_token(token, settings)

    await set_db_tenant_context(db, user_id=payload.user_id, workspace_id=None)

    user_session = await db.scalar(select(UserSession).where(UserSession.id == payload.session_id))
    now = datetime.now(tz=UTC)
    if (
        user_session is None
        or user_session.user_id != payload.user_id
        or user_session.revoked_at is not None
        or user_session.expires_at <= now
    ):
        raise AppException(
            "Session is invalid or expired",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_session",
        )

    user = await db.scalar(select(User).where(User.id == payload.user_id))
    if user is None or user.status != "active":
        raise AppException(
            "Account is disabled or unavailable",
            status_code=status.HTTP_403_FORBIDDEN,
            code="account_disabled",
        )

    return AuthContext(user=user, session=user_session, auth_via_cookie=auth_via_cookie)


async def require_csrf(
    request: Request,
    auth: AuthContext = Depends(get_auth_context),
) -> AuthContext:
    """Enforce CSRF double-submit protection for cookie-authenticated unsafe requests."""
    if (
        auth.auth_via_cookie
        and request.method in _UNSAFE_METHODS
        and not validate_csrf_headers(request)
    ):
        await record_standalone_audit_event(
            request.app.state.db_session_factory,
            action="auth.csrf.failed",
            outcome="denied",
            actor_user_id=auth.user.id,
            request_id=_get_request_id(request),
            metadata={"path": request.url.path, "method": request.method},
        )
        raise AppException(
            "CSRF validation failed",
            status_code=status.HTTP_403_FORBIDDEN,
            code="csrf_validation_failed",
        )
    return auth


async def get_workspace_context(
    workspace_id: UUID,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceContext:
    """Resolve workspace context, bind transaction RLS, and validate active membership."""
    await set_db_tenant_context(db, user_id=auth.user.id, workspace_id=workspace_id)

    stmt = (
        select(Workspace, WorkspaceMembership)
        .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
        .where(
            Workspace.id == workspace_id,
            Workspace.status == "active",
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == auth.user.id,
            WorkspaceMembership.status == "active",
        )
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        await record_standalone_audit_event(
            request.app.state.db_session_factory,
            action="authz.workspace_access_denied",
            outcome="denied",
            actor_user_id=auth.user.id,
            workspace_id=None,
            resource_type="workspace",
            resource_id=str(workspace_id),
            request_id=_get_request_id(request),
            metadata={"path": request.url.path, "method": request.method},
        )
        raise AppException(
            "Access to this workspace is denied",
            status_code=status.HTTP_403_FORBIDDEN,
            code="workspace_access_denied",
        )

    workspace, membership = row[0], row[1]
    return WorkspaceContext(
        user=auth.user,
        session=auth.session,
        workspace=workspace,
        membership=membership,
        role=WorkspaceRole(membership.role),
        auth_via_cookie=auth.auth_via_cookie,
    )


def require_workspace_permission(
    permission: Permission,
) -> Callable[..., Coroutine[Any, Any, WorkspaceContext]]:
    """Dependency factory enforcing a required workspace permission (deny-by-default)."""

    async def _dependency(
        request: Request,
        ctx: WorkspaceContext = Depends(get_workspace_context),
    ) -> WorkspaceContext:
        if not has_permission(ctx.role, permission):
            await record_standalone_audit_event(
                request.app.state.db_session_factory,
                action="authz.permission_denied",
                outcome="denied",
                actor_user_id=ctx.user.id,
                workspace_id=ctx.workspace.id,
                resource_type="workspace",
                resource_id=str(ctx.workspace.id),
                request_id=_get_request_id(request),
                metadata={
                    "required_permission": permission.value,
                    "role": ctx.role.value,
                    "path": request.url.path,
                    "method": request.method,
                },
            )
            raise AppException(
                "Insufficient permissions for this workspace operation",
                status_code=status.HTTP_403_FORBIDDEN,
                code="insufficient_permissions",
            )
        return ctx

    return _dependency


def _parse_workspace_header(request: Request) -> UUID:
    raw = request.headers.get("X-Workspace-ID")
    if not raw:
        raise AppException(
            "X-Workspace-ID header is required for workspace-scoped resources",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="missing_workspace_header",
        )
    try:
        return UUID(raw.strip())
    except ValueError as exc:
        raise AppException(
            "X-Workspace-ID header must be a valid UUID",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="invalid_workspace_header",
        ) from exc


async def get_header_workspace_context(
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceContext:
    """Resolve workspace context from X-Workspace-ID header with full RBAC & RLS binding."""
    workspace_id = _parse_workspace_header(request)
    return await get_workspace_context(
        workspace_id=workspace_id,
        request=request,
        auth=auth,
        db=db,
    )


def require_header_workspace_permission(
    permission: Permission,
) -> Callable[..., Coroutine[Any, Any, WorkspaceContext]]:
    """Dependency factory enforcing workspace permission using X-Workspace-ID header."""

    async def _dependency(
        request: Request,
        ctx: WorkspaceContext = Depends(get_header_workspace_context),
    ) -> WorkspaceContext:
        if not has_permission(ctx.role, permission):
            await record_standalone_audit_event(
                request.app.state.db_session_factory,
                action="authz.permission_denied",
                outcome="denied",
                actor_user_id=ctx.user.id,
                workspace_id=ctx.workspace.id,
                resource_type="workspace",
                resource_id=str(ctx.workspace.id),
                request_id=_get_request_id(request),
                metadata={
                    "required_permission": permission.value,
                    "role": ctx.role.value,
                    "path": request.url.path,
                    "method": request.method,
                },
            )
            raise AppException(
                "Insufficient permissions for this workspace operation",
                status_code=status.HTTP_403_FORBIDDEN,
                code="insufficient_permissions",
            )
        return ctx

    return _dependency
