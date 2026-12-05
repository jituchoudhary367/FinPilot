"""Workspace management, membership, and ownership transfer service."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.core.permissions import WorkspaceRole
from app.core.security import normalize_email
from app.db.session import set_db_tenant_context
from app.models.membership import WorkspaceMembership
from app.models.user import User
from app.models.workspace import Workspace
from app.services.audit import add_audit_event


async def create_workspace(
    db: AsyncSession,
    *,
    user: User,
    name: str,
    slug: str,
    description: str | None,
    request_id: str | None,
) -> tuple[Workspace, WorkspaceMembership]:
    """Create a workspace and assign the creator as the initial Owner."""
    await set_db_tenant_context(db, user_id=user.id, workspace_id=None)

    existing_slug = await db.scalar(select(Workspace.id).where(Workspace.slug == slug))
    if existing_slug is not None:
        raise AppException(
            "A workspace with this slug already exists",
            status_code=status.HTTP_409_CONFLICT,
            code="workspace_slug_conflict",
        )

    workspace = Workspace(
        id=uuid4(),
        name=name,
        slug=slug,
        description=description,
        owner_id=user.id,
        status="active",
    )
    db.add(workspace)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise AppException(
            "A workspace with this slug already exists",
            status_code=status.HTTP_409_CONFLICT,
            code="workspace_slug_conflict",
        ) from exc

    # Bind transaction RLS context to the newly created workspace before inserting membership.
    await set_db_tenant_context(db, user_id=user.id, workspace_id=workspace.id)

    membership = WorkspaceMembership(
        workspace_id=workspace.id,
        user_id=user.id,
        role=WorkspaceRole.OWNER.value,
        status="active",
    )
    db.add(membership)
    await db.flush()

    add_audit_event(
        db,
        action="workspace.created",
        outcome="success",
        actor_user_id=user.id,
        workspace_id=workspace.id,
        resource_type="workspace",
        resource_id=str(workspace.id),
        request_id=request_id,
        metadata={"slug": workspace.slug},
    )
    await db.commit()
    return workspace, membership


async def list_user_workspaces(
    db: AsyncSession,
    *,
    user: User,
) -> list[tuple[Workspace, WorkspaceMembership]]:
    """List active workspaces where the authenticated user holds an active membership."""
    await set_db_tenant_context(db, user_id=user.id, workspace_id=None)

    stmt = (
        select(Workspace, WorkspaceMembership)
        .join(WorkspaceMembership, WorkspaceMembership.workspace_id == Workspace.id)
        .where(
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.status == "active",
            Workspace.status == "active",
        )
        .order_by(Workspace.created_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [(row[0], row[1]) for row in rows]


async def update_workspace(
    db: AsyncSession,
    *,
    actor: User,
    workspace: Workspace,
    name: str | None,
    description: str | None,
    fields_set: set[str],
    request_id: str | None,
) -> Workspace:
    """Update permitted workspace metadata fields."""
    changed_fields: list[str] = []
    if "name" in fields_set and name is not None:
        workspace.name = name
        changed_fields.append("name")
    if "description" in fields_set:
        workspace.description = description
        changed_fields.append("description")
    workspace.updated_at = datetime.now(tz=UTC)

    add_audit_event(
        db,
        action="workspace.updated",
        outcome="success",
        actor_user_id=actor.id,
        workspace_id=workspace.id,
        resource_type="workspace",
        resource_id=str(workspace.id),
        request_id=request_id,
        metadata={"changed_fields": changed_fields},
    )
    await db.flush()
    await db.commit()
    return workspace


async def deactivate_workspace(
    db: AsyncSession,
    *,
    actor: User,
    workspace: Workspace,
    request_id: str | None,
) -> None:
    """Deactivate a workspace while retaining audit history."""
    workspace.status = "inactive"
    add_audit_event(
        db,
        action="workspace.deactivated",
        outcome="success",
        actor_user_id=actor.id,
        workspace_id=workspace.id,
        resource_type="workspace",
        resource_id=str(workspace.id),
        request_id=request_id,
    )
    await db.commit()


async def list_workspace_members(
    db: AsyncSession,
    *,
    workspace_id: UUID,
) -> list[tuple[WorkspaceMembership, User]]:
    """List active members of the authorized workspace."""
    stmt = (
        select(WorkspaceMembership, User)
        .join(User, User.id == WorkspaceMembership.user_id)
        .where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.status == "active",
        )
        .order_by(WorkspaceMembership.joined_at.asc())
    )
    rows = (await db.execute(stmt)).all()
    return [(row[0], row[1]) for row in rows]


async def add_workspace_member(
    db: AsyncSession,
    *,
    actor: User,
    workspace: Workspace,
    email: str,
    role: WorkspaceRole,
    request_id: str | None,
) -> tuple[WorkspaceMembership, User]:
    """Add an existing registered user to the workspace with a non-owner role."""
    if role == WorkspaceRole.OWNER:
        raise AppException(
            "Owner role cannot be assigned directly; use ownership transfer",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_role_assignment",
        )

    normalized = normalize_email(email)
    target_user = await db.scalar(select(User).where(User.email == normalized))
    if target_user is None or target_user.status != "active":
        raise AppException(
            "Target user account was not found or is inactive",
            status_code=status.HTTP_404_NOT_FOUND,
            code="user_not_found",
        )

    existing = await db.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.user_id == target_user.id,
        )
    )
    if existing is not None:
        if existing.status == "active":
            raise AppException(
                "User is already a member of this workspace",
                status_code=status.HTTP_409_CONFLICT,
                code="member_already_exists",
            )
        existing.status = "active"
        existing.role = role.value
        existing.joined_at = datetime.now(tz=UTC)
        membership = existing
    else:
        membership = WorkspaceMembership(
            workspace_id=workspace.id,
            user_id=target_user.id,
            role=role.value,
            status="active",
        )
        db.add(membership)
        await db.flush()

    add_audit_event(
        db,
        action="membership.added",
        outcome="success",
        actor_user_id=actor.id,
        workspace_id=workspace.id,
        resource_type="workspace_membership",
        resource_id=str(membership.id),
        request_id=request_id,
        metadata={"target_user_id": str(target_user.id), "role": role.value},
    )
    await db.flush()
    await db.commit()
    return membership, target_user


async def update_workspace_member_role(
    db: AsyncSession,
    *,
    actor: User,
    workspace: Workspace,
    target_user_id: UUID,
    new_role: WorkspaceRole,
    request_id: str | None,
) -> tuple[WorkspaceMembership, User]:
    """Change another workspace member's role without allowing self-elevation."""
    if target_user_id == actor.id:
        raise AppException(
            "Users cannot modify their own workspace role",
            status_code=status.HTTP_403_FORBIDDEN,
            code="self_role_change_forbidden",
        )

    if new_role == WorkspaceRole.OWNER:
        raise AppException(
            "Use ownership transfer to assign a new workspace owner",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="invalid_role_assignment",
        )

    stmt = (
        select(WorkspaceMembership, User)
        .join(User, User.id == WorkspaceMembership.user_id)
        .where(
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.user_id == target_user_id,
            WorkspaceMembership.status == "active",
        )
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        raise AppException(
            "Workspace member not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="member_not_found",
        )

    membership, target_user = row[0], row[1]
    if membership.role == WorkspaceRole.OWNER.value:
        raise AppException(
            "Workspace owner role cannot be modified directly",
            status_code=status.HTTP_403_FORBIDDEN,
            code="owner_role_immutable",
        )

    previous_role = membership.role
    membership.role = new_role.value

    add_audit_event(
        db,
        action="membership.role_changed",
        outcome="success",
        actor_user_id=actor.id,
        workspace_id=workspace.id,
        resource_type="workspace_membership",
        resource_id=str(membership.id),
        request_id=request_id,
        metadata={
            "target_user_id": str(target_user_id),
            "previous_role": previous_role,
            "new_role": new_role.value,
        },
    )
    await db.flush()
    await db.commit()
    return membership, target_user


async def remove_workspace_member(
    db: AsyncSession,
    *,
    actor: User,
    workspace: Workspace,
    target_user_id: UUID,
    request_id: str | None,
) -> None:
    """Remove a member or allow a non-owner member to leave a workspace."""
    membership = await db.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.user_id == target_user_id,
            WorkspaceMembership.status == "active",
        )
    )
    if membership is None:
        raise AppException(
            "Workspace member not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="member_not_found",
        )

    if membership.role == WorkspaceRole.OWNER.value:
        owner_count = await db.scalar(
            select(func.count(WorkspaceMembership.id)).where(
                WorkspaceMembership.workspace_id == workspace.id,
                WorkspaceMembership.role == WorkspaceRole.OWNER.value,
                WorkspaceMembership.status == "active",
            )
        )
        if (owner_count or 0) <= 1:
            raise AppException(
                "Cannot remove the final workspace owner; transfer ownership first",
                status_code=status.HTTP_409_CONFLICT,
                code="final_owner_protected",
            )

    membership.status = "removed"
    action = "membership.left" if target_user_id == actor.id else "membership.removed"
    add_audit_event(
        db,
        action=action,
        outcome="success",
        actor_user_id=actor.id,
        workspace_id=workspace.id,
        resource_type="workspace_membership",
        resource_id=str(membership.id),
        request_id=request_id,
        metadata={"target_user_id": str(target_user_id)},
    )
    await db.commit()


async def transfer_workspace_ownership(
    db: AsyncSession,
    *,
    actor: User,
    actor_membership: WorkspaceMembership,
    workspace: Workspace,
    new_owner_user_id: UUID,
    request_id: str | None,
) -> Workspace:
    """Explicitly transfer workspace ownership to another active member."""
    if new_owner_user_id == actor.id:
        raise AppException(
            "Target user is already the workspace owner",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="already_owner",
        )

    stmt = (
        select(WorkspaceMembership, User)
        .join(User, User.id == WorkspaceMembership.user_id)
        .where(
            WorkspaceMembership.workspace_id == workspace.id,
            WorkspaceMembership.user_id == new_owner_user_id,
            WorkspaceMembership.status == "active",
        )
    )
    row = (await db.execute(stmt)).first()
    if row is None or row[1].status != "active":
        raise AppException(
            "New owner must be an active member of this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="target_member_not_found",
        )

    target_membership = row[0]
    previous_owner_id = workspace.owner_id
    workspace.owner_id = new_owner_user_id
    workspace.updated_at = datetime.now(tz=UTC)
    actor_membership.role = WorkspaceRole.ADMIN.value
    target_membership.role = WorkspaceRole.OWNER.value

    add_audit_event(
        db,
        action="workspace.ownership_transferred",
        outcome="success",
        actor_user_id=actor.id,
        workspace_id=workspace.id,
        resource_type="workspace",
        resource_id=str(workspace.id),
        request_id=request_id,
        metadata={
            "previous_owner_id": str(previous_owner_id),
            "new_owner_id": str(new_owner_user_id),
        },
    )
    await db.flush()
    await db.commit()
    return workspace
