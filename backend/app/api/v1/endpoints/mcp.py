"""Workspace-scoped Centralized MCP Gateway API v1 endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.config import Settings
from app.core.errors import AppException
from app.core.permissions import Permission
from app.db.session import get_db_session
from app.mcp.cache import MCPCacheManager
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry, build_telemetry_summary
from app.repositories.mcp_repository import (
    MCPCredentialRepository,
    MCPExecutionRepository,
    MCPServerRepository,
    MCPToolPermissionRepository,
    MCPToolRepository,
)
from app.schemas.auth import MessageResponse
from app.schemas.common import PaginatedResponse
from app.schemas.mcp import (
    MCPCredentialCreateRequest,
    MCPCredentialResponse,
    MCPCredentialRotateRequest,
    MCPExecuteRequest,
    MCPExecuteResponse,
    MCPExecutionRecordResponse,
    MCPServerCreateRequest,
    MCPServerDiscoveryResponse,
    MCPServerHealthResponse,
    MCPServerResponse,
    MCPServerUpdateRequest,
    MCPTelemetrySummaryResponse,
    MCPToolApprovalRequest,
    MCPToolDisableRequest,
    MCPToolPermissionCreateRequest,
    MCPToolPermissionResponse,
    MCPToolPermissionUpdateRequest,
    MCPToolResponse,
)
from app.services.mcp_execution_service import execute_mcp_tool
from app.services.mcp_gateway_service import (
    approve_mcp_tool,
    connect_mcp_server,
    create_mcp_credential,
    disable_mcp_tool,
    disconnect_mcp_server,
    discover_mcp_server_tools,
    get_mcp_server_health,
    grant_mcp_tool_permission,
    register_mcp_server,
    require_workspace_server,
    require_workspace_tool,
    revoke_mcp_credential,
    revoke_mcp_tool_permission,
    rotate_mcp_credential,
    update_mcp_server,
    update_mcp_tool_permission,
)

mcp_router = APIRouter(prefix="/mcp", tags=["MCP Gateway"])


def _req_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _redis(request: Request) -> Redis | None:
    return getattr(request.app.state, "redis_client", None)


def _conn_manager(request: Request) -> MCPConnectionManager:
    return request.app.state.mcp_connection_manager


def _telemetry(request: Request) -> MCPTelemetryRegistry:
    return request.app.state.mcp_telemetry


@mcp_router.post(
    "/servers",
    response_model=MCPServerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a workspace MCP server",
)
async def register_server_endpoint(
    payload: MCPServerCreateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPServerResponse:
    server = await register_mcp_server(
        db,
        workspace_id=ctx.workspace.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        settings=_settings(request),
        request_id=_req_id(request),
    )
    return MCPServerResponse.model_validate(server)


@mcp_router.get(
    "/servers",
    response_model=PaginatedResponse[MCPServerResponse],
    status_code=status.HTTP_200_OK,
    summary="List registered workspace MCP servers",
)
async def list_servers_endpoint(
    provider_code: str | None = Query(default=None),
    server_status: str | None = Query(default=None, alias="status"),
    is_enabled: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[MCPServerResponse]:
    items, total = await MCPServerRepository.list_servers(
        db,
        ctx.workspace.id,
        provider_code=provider_code.upper() if provider_code else None,
        status=server_status,
        is_enabled=is_enabled,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[MCPServerResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@mcp_router.get(
    "/servers/{server_id}",
    response_model=MCPServerResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace MCP server details",
)
async def get_server_endpoint(
    server_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPServerResponse:
    server = await require_workspace_server(db, ctx.workspace.id, server_id)
    return MCPServerResponse.model_validate(server)


@mcp_router.patch(
    "/servers/{server_id}",
    response_model=MCPServerResponse,
    status_code=status.HTTP_200_OK,
    summary="Update workspace MCP server configuration",
)
async def update_server_endpoint(
    server_id: UUID,
    payload: MCPServerUpdateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPServerResponse:
    server = await update_mcp_server(
        db,
        workspace_id=ctx.workspace.id,
        server_id=server_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        settings=_settings(request),
        connection_manager=_conn_manager(request),
        cache_manager=MCPCacheManager(_redis(request)),
        request_id=_req_id(request),
    )
    return MCPServerResponse.model_validate(server)


@mcp_router.post(
    "/servers/{server_id}/connect",
    response_model=MCPServerResponse,
    status_code=status.HTTP_200_OK,
    summary="Connect and initialize a protocol session with an MCP server",
)
async def connect_server_endpoint(
    server_id: UUID,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPServerResponse:
    server = await connect_mcp_server(
        db,
        workspace_id=ctx.workspace.id,
        server_id=server_id,
        actor_user_id=ctx.user.id,
        connection_manager=_conn_manager(request),
        request_id=_req_id(request),
    )
    return MCPServerResponse.model_validate(server)


@mcp_router.post(
    "/servers/{server_id}/disconnect",
    response_model=MCPServerResponse,
    status_code=status.HTTP_200_OK,
    summary="Disconnect an active MCP server session",
)
async def disconnect_server_endpoint(
    server_id: UUID,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPServerResponse:
    server = await disconnect_mcp_server(
        db,
        workspace_id=ctx.workspace.id,
        server_id=server_id,
        actor_user_id=ctx.user.id,
        connection_manager=_conn_manager(request),
        request_id=_req_id(request),
    )
    return MCPServerResponse.model_validate(server)


@mcp_router.get(
    "/servers/{server_id}/health",
    response_model=MCPServerHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Inspect health and circuit breaker state of an MCP server",
)
async def server_health_endpoint(
    server_id: UUID,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPServerHealthResponse:
    return await get_mcp_server_health(
        db,
        workspace_id=ctx.workspace.id,
        server_id=server_id,
        connection_manager=_conn_manager(request),
    )


@mcp_router.post(
    "/servers/{server_id}/discover",
    response_model=MCPServerDiscoveryResponse,
    status_code=status.HTTP_200_OK,
    summary="Discover tools from an MCP server and flag schema changes",
)
async def discover_tools_endpoint(
    server_id: UUID,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPServerDiscoveryResponse:
    return await discover_mcp_server_tools(
        db,
        workspace_id=ctx.workspace.id,
        server_id=server_id,
        actor_user_id=ctx.user.id,
        connection_manager=_conn_manager(request),
        cache_manager=MCPCacheManager(_redis(request)),
        request_id=_req_id(request),
    )


@mcp_router.get(
    "/tools",
    response_model=PaginatedResponse[MCPToolResponse],
    status_code=status.HTTP_200_OK,
    summary="List discovered workspace MCP tools",
)
async def list_tools_endpoint(
    server_id: UUID | None = Query(default=None),
    provider_code: str | None = Query(default=None),
    approval_status: str | None = Query(default=None),
    is_enabled: bool | None = Query(default=None),
    data_category: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[MCPToolResponse]:
    items, total = await MCPToolRepository.list_tools(
        db,
        ctx.workspace.id,
        server_id=server_id,
        provider_code=provider_code.upper() if provider_code else None,
        approval_status=approval_status,
        is_enabled=is_enabled,
        data_category=data_category,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[MCPToolResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@mcp_router.get(
    "/tools/{tool_id}",
    response_model=MCPToolResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace MCP tool details",
)
async def get_tool_endpoint(
    tool_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPToolResponse:
    tool = await require_workspace_tool(db, ctx.workspace.id, tool_id)
    return MCPToolResponse.model_validate(tool)


@mcp_router.post(
    "/tools/{tool_id}/approve",
    response_model=MCPToolResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve and enable a read-only MCP tool",
)
async def approve_tool_endpoint(
    tool_id: UUID,
    payload: MCPToolApprovalRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPToolResponse:
    tool = await approve_mcp_tool(
        db,
        workspace_id=ctx.workspace.id,
        tool_id=tool_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        request_id=_req_id(request),
    )
    return MCPToolResponse.model_validate(tool)


@mcp_router.post(
    "/tools/{tool_id}/disable",
    response_model=MCPToolResponse,
    status_code=status.HTTP_200_OK,
    summary="Disable or reject an MCP tool",
)
async def disable_tool_endpoint(
    tool_id: UUID,
    payload: MCPToolDisableRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPToolResponse:
    tool = await disable_mcp_tool(
        db,
        workspace_id=ctx.workspace.id,
        tool_id=tool_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        cache_manager=MCPCacheManager(_redis(request)),
        request_id=_req_id(request),
    )
    return MCPToolResponse.model_validate(tool)


@mcp_router.get(
    "/permissions",
    response_model=PaginatedResponse[MCPToolPermissionResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace MCP tool permissions",
)
async def list_permissions_endpoint(
    agent_identity: str | None = Query(default=None),
    server_id: UUID | None = Query(default=None),
    tool_id: UUID | None = Query(default=None),
    is_enabled: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[MCPToolPermissionResponse]:
    items, total = await MCPToolPermissionRepository.list_permissions(
        db,
        ctx.workspace.id,
        agent_identity=agent_identity.lower() if agent_identity else None,
        server_id=server_id,
        tool_id=tool_id,
        is_enabled=is_enabled,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[MCPToolPermissionResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@mcp_router.post(
    "/permissions",
    response_model=MCPToolPermissionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Grant an agent/service permission to use an approved MCP tool",
)
async def grant_permission_endpoint(
    payload: MCPToolPermissionCreateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPToolPermissionResponse:
    permission = await grant_mcp_tool_permission(
        db,
        workspace_id=ctx.workspace.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        request_id=_req_id(request),
    )
    return MCPToolPermissionResponse.model_validate(permission)


@mcp_router.patch(
    "/permissions/{permission_id}",
    response_model=MCPToolPermissionResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a workspace MCP tool permission grant",
)
async def update_permission_endpoint(
    permission_id: UUID,
    payload: MCPToolPermissionUpdateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPToolPermissionResponse:
    permission = await update_mcp_tool_permission(
        db,
        workspace_id=ctx.workspace.id,
        permission_id=permission_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        request_id=_req_id(request),
    )
    return MCPToolPermissionResponse.model_validate(permission)


@mcp_router.delete(
    "/permissions/{permission_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke a workspace MCP tool permission grant",
)
async def revoke_permission_endpoint(
    permission_id: UUID,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    await revoke_mcp_tool_permission(
        db,
        workspace_id=ctx.workspace.id,
        permission_id=permission_id,
        actor_user_id=ctx.user.id,
        request_id=_req_id(request),
    )
    return MessageResponse(message="MCP tool permission revoked")


@mcp_router.get(
    "/credentials",
    response_model=PaginatedResponse[MCPCredentialResponse],
    status_code=status.HTTP_200_OK,
    summary="List encrypted MCP credential metadata (never exposes secrets)",
)
async def list_credentials_endpoint(
    server_id: UUID | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[MCPCredentialResponse]:
    items, total = await MCPCredentialRepository.list_credentials(
        db,
        ctx.workspace.id,
        server_id=server_id,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[MCPCredentialResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@mcp_router.post(
    "/credentials",
    response_model=MCPCredentialResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Store an encrypted MCP provider credential",
)
async def create_credential_endpoint(
    payload: MCPCredentialCreateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPCredentialResponse:
    cred = await create_mcp_credential(
        db,
        workspace_id=ctx.workspace.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        settings=_settings(request),
        connection_manager=_conn_manager(request),
        request_id=_req_id(request),
    )
    return MCPCredentialResponse.model_validate(cred)


@mcp_router.post(
    "/credentials/{credential_id}/rotate",
    response_model=MCPCredentialResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate an encrypted MCP credential secret",
)
async def rotate_credential_endpoint(
    credential_id: UUID,
    payload: MCPCredentialRotateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPCredentialResponse:
    cred = await rotate_mcp_credential(
        db,
        workspace_id=ctx.workspace.id,
        credential_id=credential_id,
        actor_user_id=ctx.user.id,
        payload=payload,
        settings=_settings(request),
        connection_manager=_conn_manager(request),
        request_id=_req_id(request),
    )
    return MCPCredentialResponse.model_validate(cred)


@mcp_router.post(
    "/credentials/{credential_id}/revoke",
    response_model=MCPCredentialResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke an encrypted MCP credential",
)
async def revoke_credential_endpoint(
    credential_id: UUID,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPCredentialResponse:
    cred = await revoke_mcp_credential(
        db,
        workspace_id=ctx.workspace.id,
        credential_id=credential_id,
        actor_user_id=ctx.user.id,
        connection_manager=_conn_manager(request),
        request_id=_req_id(request),
    )
    return MCPCredentialResponse.model_validate(cred)


@mcp_router.post(
    "/execute",
    response_model=MCPExecuteResponse,
    status_code=status.HTTP_200_OK,
    summary="Execute an approved read-only MCP tool cleanly through the gateway",
)
async def execute_tool_endpoint(
    payload: MCPExecuteRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_EXECUTE)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPExecuteResponse:
    return await execute_mcp_tool(
        db,
        workspace_id=ctx.workspace.id,
        caller_user_id=ctx.user.id,
        payload=payload,
        settings=_settings(request),
        redis_client=_redis(request),
        connection_manager=_conn_manager(request),
        cache_manager=MCPCacheManager(_redis(request)),
        telemetry=_telemetry(request),
        request_id=_req_id(request),
    )


@mcp_router.get(
    "/executions",
    response_model=PaginatedResponse[MCPExecutionRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace MCP execution logs",
)
async def list_executions_endpoint(
    server_id: UUID | None = Query(default=None),
    tool_id: UUID | None = Query(default=None),
    provider_code: str | None = Query(default=None),
    agent_identity: str | None = Query(default=None),
    execution_status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[MCPExecutionRecordResponse]:
    items, total = await MCPExecutionRepository.list_executions(
        db,
        ctx.workspace.id,
        server_id=server_id,
        tool_id=tool_id,
        provider_code=provider_code.upper() if provider_code else None,
        agent_identity=agent_identity.lower() if agent_identity else None,
        execution_status=execution_status,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[MCPExecutionRecordResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@mcp_router.get(
    "/executions/{execution_id}",
    response_model=MCPExecutionRecordResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace MCP execution log details",
)
async def get_execution_endpoint(
    execution_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPExecutionRecordResponse:
    record = await MCPExecutionRepository.get_by_id(db, ctx.workspace.id, execution_id)
    if record is None:
        raise AppException(
            "MCP execution record was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="mcp_execution_not_found",
        )
    return MCPExecutionRecordResponse.model_validate(record)


@mcp_router.get(
    "/telemetry",
    response_model=MCPTelemetrySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace MCP gateway telemetry and provider compatibility matrix",
)
async def telemetry_summary_endpoint(
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.MCP_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> MCPTelemetrySummaryResponse:
    rows = await MCPExecutionRepository.list_all_for_telemetry(db, ctx.workspace.id)
    return build_telemetry_summary(ctx.workspace.id, rows)
