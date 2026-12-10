"""Workspace-scoped operational cost, usage, and quota inspection endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.config import Settings, get_settings
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.observability.cost import get_workspace_usage_summary

operations_router = APIRouter(prefix="/operations", tags=["Operations & Cost Management"])


@operations_router.get(
    "/usage",
    status_code=status.HTTP_200_OK,
    summary="Inspect workspace-scoped token, MCP call, export, and concurrency usage",
)
async def get_workspace_operations_usage(
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESEARCH_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    """Return workspace-scoped usage metrics without exposing other workspaces' costs."""
    settings: Settings = get_settings()
    return await get_workspace_usage_summary(db, workspace_id=ctx.workspace.id, settings=settings)
