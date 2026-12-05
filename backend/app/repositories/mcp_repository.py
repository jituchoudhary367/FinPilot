"""Workspace-scoped repositories for Centralized MCP Gateway persistence."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.mcp_credential import MCPCredential
from app.models.mcp_execution import MCPExecution
from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.models.mcp_tool_permission import MCPToolPermission
from app.repositories.base import apply_exact_filters, paginate_scalars


class MCPServerRepository:
    """Data access helpers for workspace-scoped MCP servers."""

    @staticmethod
    async def get_by_id(db: AsyncSession, workspace_id: UUID, server_id: UUID) -> MCPServer | None:
        return await db.scalar(
            select(MCPServer).where(
                MCPServer.workspace_id == workspace_id,
                MCPServer.id == server_id,
            )
        )

    @staticmethod
    async def get_by_name(db: AsyncSession, workspace_id: UUID, name: str) -> MCPServer | None:
        return await db.scalar(
            select(MCPServer).where(
                MCPServer.workspace_id == workspace_id,
                MCPServer.name == name,
            )
        )

    @staticmethod
    async def list_servers(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        provider_code: str | None = None,
        status: str | None = None,
        is_enabled: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MCPServer], int]:
        stmt = select(MCPServer).where(MCPServer.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                MCPServer.provider_code == provider_code if provider_code is not None else None,
                MCPServer.status == status if status is not None else None,
                MCPServer.is_enabled == is_enabled if is_enabled is not None else None,
            ],
        ).order_by(MCPServer.created_at.desc(), MCPServer.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)


class MCPToolRepository:
    """Data access helpers for discovered MCP tools."""

    @staticmethod
    async def get_by_id(db: AsyncSession, workspace_id: UUID, tool_id: UUID) -> MCPTool | None:
        return await db.scalar(
            select(MCPTool).where(
                MCPTool.workspace_id == workspace_id,
                MCPTool.id == tool_id,
            )
        )

    @staticmethod
    async def get_by_server_and_name(
        db: AsyncSession, workspace_id: UUID, server_id: UUID, tool_name: str
    ) -> MCPTool | None:
        return await db.scalar(
            select(MCPTool).where(
                MCPTool.workspace_id == workspace_id,
                MCPTool.server_id == server_id,
                MCPTool.tool_name == tool_name,
            )
        )

    @staticmethod
    async def list_for_server(
        db: AsyncSession, workspace_id: UUID, server_id: UUID
    ) -> list[MCPTool]:
        stmt = (
            select(MCPTool)
            .where(
                MCPTool.workspace_id == workspace_id,
                MCPTool.server_id == server_id,
            )
            .order_by(MCPTool.tool_name.asc())
        )
        return list((await db.scalars(stmt)).all())

    @staticmethod
    async def count_for_server(db: AsyncSession, workspace_id: UUID, server_id: UUID) -> int:
        return int(
            (
                await db.scalar(
                    select(func.count(MCPTool.id)).where(
                        MCPTool.workspace_id == workspace_id,
                        MCPTool.server_id == server_id,
                    )
                )
            )
            or 0
        )

    @staticmethod
    async def list_tools(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        server_id: UUID | None = None,
        provider_code: str | None = None,
        approval_status: str | None = None,
        is_enabled: bool | None = None,
        data_category: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MCPTool], int]:
        stmt = select(MCPTool).where(MCPTool.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                MCPTool.server_id == server_id if server_id is not None else None,
                MCPTool.provider_code == provider_code if provider_code is not None else None,
                MCPTool.approval_status == approval_status if approval_status is not None else None,
                MCPTool.is_enabled == is_enabled if is_enabled is not None else None,
                MCPTool.data_category == data_category if data_category is not None else None,
            ],
        ).order_by(MCPTool.tool_name.asc(), MCPTool.id.asc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)


class MCPToolPermissionRepository:
    """Data access helpers for workspace MCP tool authorization grants."""

    @staticmethod
    async def get_by_id(
        db: AsyncSession, workspace_id: UUID, permission_id: UUID
    ) -> MCPToolPermission | None:
        return await db.scalar(
            select(MCPToolPermission).where(
                MCPToolPermission.workspace_id == workspace_id,
                MCPToolPermission.id == permission_id,
            )
        )

    @staticmethod
    async def get_for_agent_and_tool(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        agent_identity: str,
        tool_id: UUID,
    ) -> MCPToolPermission | None:
        return await db.scalar(
            select(MCPToolPermission).where(
                MCPToolPermission.workspace_id == workspace_id,
                MCPToolPermission.agent_identity == agent_identity,
                MCPToolPermission.tool_id == tool_id,
            )
        )

    @staticmethod
    async def list_permissions(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        agent_identity: str | None = None,
        server_id: UUID | None = None,
        tool_id: UUID | None = None,
        is_enabled: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MCPToolPermission], int]:
        stmt = select(MCPToolPermission).where(MCPToolPermission.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                MCPToolPermission.agent_identity == agent_identity
                if agent_identity is not None
                else None,
                MCPToolPermission.server_id == server_id if server_id is not None else None,
                MCPToolPermission.tool_id == tool_id if tool_id is not None else None,
                MCPToolPermission.is_enabled == is_enabled if is_enabled is not None else None,
            ],
        ).order_by(MCPToolPermission.created_at.desc(), MCPToolPermission.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)


class MCPCredentialRepository:
    """Data access helpers for encrypted workspace MCP credentials."""

    @staticmethod
    async def get_by_id(
        db: AsyncSession, workspace_id: UUID, credential_id: UUID
    ) -> MCPCredential | None:
        return await db.scalar(
            select(MCPCredential).where(
                MCPCredential.workspace_id == workspace_id,
                MCPCredential.id == credential_id,
            )
        )

    @staticmethod
    async def list_active_for_server(
        db: AsyncSession, workspace_id: UUID, server_id: UUID
    ) -> list[MCPCredential]:
        stmt = (
            select(MCPCredential)
            .where(
                MCPCredential.workspace_id == workspace_id,
                MCPCredential.server_id == server_id,
                MCPCredential.is_active.is_(True),
            )
            .order_by(MCPCredential.created_at.asc())
        )
        return list((await db.scalars(stmt)).all())

    @staticmethod
    async def list_credentials(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        server_id: UUID | None = None,
        is_active: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MCPCredential], int]:
        stmt = select(MCPCredential).where(MCPCredential.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                MCPCredential.server_id == server_id if server_id is not None else None,
                MCPCredential.is_active == is_active if is_active is not None else None,
            ],
        ).order_by(MCPCredential.created_at.desc(), MCPCredential.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)


class MCPExecutionRepository:
    """Data access helpers for persistent MCP gateway execution telemetry."""

    @staticmethod
    async def get_by_id(
        db: AsyncSession, workspace_id: UUID, execution_id: UUID
    ) -> MCPExecution | None:
        return await db.scalar(
            select(MCPExecution).where(
                MCPExecution.workspace_id == workspace_id,
                MCPExecution.id == execution_id,
            )
        )

    @staticmethod
    async def list_executions(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        server_id: UUID | None = None,
        tool_id: UUID | None = None,
        provider_code: str | None = None,
        agent_identity: str | None = None,
        execution_status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MCPExecution], int]:
        stmt = select(MCPExecution).where(MCPExecution.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                MCPExecution.server_id == server_id if server_id is not None else None,
                MCPExecution.tool_id == tool_id if tool_id is not None else None,
                MCPExecution.provider_code == provider_code if provider_code is not None else None,
                MCPExecution.agent_identity == agent_identity
                if agent_identity is not None
                else None,
                MCPExecution.execution_status == execution_status
                if execution_status is not None
                else None,
            ],
        ).order_by(MCPExecution.requested_at.desc(), MCPExecution.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def list_all_for_telemetry(
        db: AsyncSession, workspace_id: UUID, *, limit: int = 5000
    ) -> list[MCPExecution]:
        stmt = (
            select(MCPExecution)
            .where(MCPExecution.workspace_id == workspace_id)
            .order_by(MCPExecution.requested_at.desc())
            .limit(limit)
        )
        return list((await db.scalars(stmt)).all())
