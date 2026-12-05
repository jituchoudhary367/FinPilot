"""Workspace management, membership, and ownership transfer endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    WorkspaceContext,
    get_auth_context,
    get_workspace_context,
    require_csrf,
    require_workspace_permission,
)
from app.core.errors import AppException
from app.core.permissions import Permission, WorkspaceRole, get_permissions_for_role, has_permission
from app.db.session import get_db_session
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.models.workspace import Workspace
from app.schemas.auth import MessageResponse
from app.schemas.workspace import (
    OwnershipTransferRequest,
    WorkspaceCreateRequest,
    WorkspaceMemberAddRequest,
    WorkspaceMemberResponse,
    WorkspaceMemberRoleUpdateRequest,
    WorkspaceResponse,
    WorkspaceUpdateRequest,
)
from app.services.audit import record_standalone_audit_event
from app.services.workspace import (
    add_workspace_member,
    create_workspace,
    deactivate_workspace,
    list_user_workspaces,
    list_workspace_members,
    remove_workspace_member,
    transfer_workspace_ownership,
    update_workspace,
    update_workspace_member_role,
)

workspaces_router = APIRouter(prefix="/workspaces", tags=["Workspaces"])


def _to_workspace_response(workspace: Workspace, role: WorkspaceRole) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        slug=workspace.slug,
        description=workspace.description,
        owner_id=workspace.owner_id,
        status=workspace.status,
        current_user_role=role,
        permissions=get_permissions_for_role(role),
        created_at=workspace.created_at,
        updated_at=workspace.updated_at,
    )


def _to_member_response(membership: WorkspaceMembership, user: User) -> WorkspaceMemberResponse:
    return WorkspaceMemberResponse(
        id=membership.id,
        workspace_id=membership.workspace_id,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=WorkspaceRole(membership.role),
        status=membership.status,
        joined_at=membership.joined_at,
    )


@workspaces_router.post(
    "",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new workspace",
)
async def create_workspace_endpoint(
    payload: WorkspaceCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_csrf),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceResponse:
    """Create a workspace and assign the authenticated creator as Owner."""
    try:
        resolved_slug = payload.resolved_slug()
    except ValueError as exc:
        raise AppException(
            str(exc),
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="invalid_workspace_slug",
        ) from exc

    workspace, membership = await create_workspace(
        db,
        user=auth.user,
        name=payload.name,
        slug=resolved_slug,
        description=payload.description,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_workspace_response(workspace, WorkspaceRole(membership.role))


@workspaces_router.get(
    "",
    response_model=list[WorkspaceResponse],
    status_code=status.HTTP_200_OK,
    summary="List accessible workspaces",
)
async def list_workspaces_endpoint(
    auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db_session),
) -> list[WorkspaceResponse]:
    """Return active workspaces where the authenticated user is a member."""
    items = await list_user_workspaces(db, user=auth.user)
    return [
        _to_workspace_response(workspace, WorkspaceRole(membership.role))
        for workspace, membership in items
    ]


@workspaces_router.get(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve workspace details and context",
)
async def get_workspace_endpoint(
    ctx: WorkspaceContext = Depends(require_workspace_permission(Permission.WORKSPACE_READ)),
) -> WorkspaceResponse:
    """Retrieve an authorized workspace and the caller's role/permissions."""
    return _to_workspace_response(ctx.workspace, ctx.role)


@workspaces_router.patch(
    "/{workspace_id}",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_200_OK,
    summary="Update workspace metadata",
)
async def update_workspace_endpoint(
    payload: WorkspaceUpdateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_workspace_permission(Permission.WORKSPACE_UPDATE)),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceResponse:
    """Update workspace name or description (Owner/Admin only)."""
    updated = await update_workspace(
        db,
        actor=ctx.user,
        workspace=ctx.workspace,
        name=payload.name,
        description=payload.description,
        fields_set=payload.model_fields_set,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_workspace_response(updated, ctx.role)


@workspaces_router.delete(
    "/{workspace_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Deactivate a workspace",
)
async def delete_workspace_endpoint(
    request: Request,
    ctx: WorkspaceContext = Depends(require_workspace_permission(Permission.WORKSPACE_DELETE)),
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Deactivate a workspace (Owner only)."""
    await deactivate_workspace(
        db,
        actor=ctx.user,
        workspace=ctx.workspace,
        request_id=getattr(request.state, "request_id", None),
    )
    return MessageResponse(message="Workspace deactivated")


@workspaces_router.get(
    "/{workspace_id}/members",
    response_model=list[WorkspaceMemberResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace members",
)
async def list_members_endpoint(
    ctx: WorkspaceContext = Depends(require_workspace_permission(Permission.MEMBER_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> list[WorkspaceMemberResponse]:
    """List active members of the authorized workspace."""
    rows = await list_workspace_members(db, workspace_id=ctx.workspace.id)
    return [_to_member_response(membership, user) for membership, user in rows]


@workspaces_router.post(
    "/{workspace_id}/members",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an existing user to the workspace",
)
async def add_member_endpoint(
    payload: WorkspaceMemberAddRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_workspace_permission(Permission.MEMBER_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceMemberResponse:
    """Add an existing registered user to the workspace (Owner/Admin only)."""
    membership, target_user = await add_workspace_member(
        db,
        actor=ctx.user,
        workspace=ctx.workspace,
        email=payload.email,
        role=payload.role,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_member_response(membership, target_user)


@workspaces_router.patch(
    "/{workspace_id}/members/{user_id}",
    response_model=WorkspaceMemberResponse,
    status_code=status.HTTP_200_OK,
    summary="Change a workspace member's role",
)
async def update_member_role_endpoint(
    user_id: UUID,
    payload: WorkspaceMemberRoleUpdateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_workspace_permission(Permission.MEMBER_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceMemberResponse:
    """Update another member's workspace role (Owner/Admin only; no self-elevation)."""
    membership, target_user = await update_workspace_member_role(
        db,
        actor=ctx.user,
        workspace=ctx.workspace,
        target_user_id=user_id,
        new_role=payload.role,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_member_response(membership, target_user)


@workspaces_router.delete(
    "/{workspace_id}/members/{user_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Remove a member or leave the workspace",
)
async def remove_member_endpoint(
    user_id: UUID,
    request: Request,
    ctx: WorkspaceContext = Depends(get_workspace_context),
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    """Remove a member (Owner/Admin) or allow a non-owner member to leave."""
    is_self = user_id == ctx.user.id
    if not is_self and not has_permission(ctx.role, Permission.MEMBER_MANAGE):
        await record_standalone_audit_event(
            request.app.state.db_session_factory,
            action="authz.permission_denied",
            outcome="denied",
            actor_user_id=ctx.user.id,
            workspace_id=ctx.workspace.id,
            resource_type="workspace_membership",
            resource_id=str(user_id),
            request_id=getattr(request.state, "request_id", None),
            metadata={"required_permission": Permission.MEMBER_MANAGE.value},
        )
        raise AppException(
            "Insufficient permissions to remove another workspace member",
            status_code=status.HTTP_403_FORBIDDEN,
            code="insufficient_permissions",
        )

    await remove_workspace_member(
        db,
        actor=ctx.user,
        workspace=ctx.workspace,
        target_user_id=user_id,
        request_id=getattr(request.state, "request_id", None),
    )
    return MessageResponse(
        message="Left workspace successfully" if is_self else "Member removed successfully"
    )


@workspaces_router.post(
    "/{workspace_id}/transfer-ownership",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_200_OK,
    summary="Transfer workspace ownership",
)
async def transfer_ownership_endpoint(
    payload: OwnershipTransferRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(
        require_workspace_permission(Permission.WORKSPACE_TRANSFER_OWNERSHIP)
    ),
    db: AsyncSession = Depends(get_db_session),
) -> WorkspaceResponse:
    """Transfer workspace ownership to an existing active member (Owner only)."""
    updated = await transfer_workspace_ownership(
        db,
        actor=ctx.user,
        actor_membership=ctx.membership,
        workspace=ctx.workspace,
        new_owner_user_id=payload.new_owner_user_id,
        request_id=getattr(request.state, "request_id", None),
    )
    # Previous owner is demoted to Admin after successful transfer.
    return _to_workspace_response(updated, WorkspaceRole.ADMIN)
