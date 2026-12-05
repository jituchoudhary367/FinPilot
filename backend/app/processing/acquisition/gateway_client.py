"""MCP Gateway client boundary for Phase 5 raw financial data acquisition."""

from datetime import UTC
from uuid import UUID

from fastapi import status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppException
from app.core.mcp_types import MCPExecutionStatus
from app.mcp.cache import MCPCacheManager
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.schemas.mcp import MCPExecuteRequest, MCPExecuteResponse
from app.services.mcp_execution_service import execute_mcp_tool


async def acquire_via_mcp_gateway(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    server_id: UUID,
    tool_id: UUID | None,
    tool_name: str | None,
    agent_identity: str,
    arguments: dict[str, object],
    bypass_cache: bool,
    correlation_id: str | None,
    settings: Settings,
    redis_client: Redis | None,
    connection_manager: MCPConnectionManager,
    telemetry: MCPTelemetryRegistry,
    request_id: str | None,
) -> MCPExecuteResponse:
    """Invoke an approved MCP tool strictly through the Phase 4 Centralized MCP Gateway."""
    req = MCPExecuteRequest(
        server_id=server_id,
        tool_id=tool_id,
        tool_name=tool_name,
        agent_identity=agent_identity,
        arguments=dict(arguments),
        bypass_cache=bypass_cache,
        correlation_id=correlation_id,
    )
    response = await execute_mcp_tool(
        db,
        workspace_id=workspace_id,
        caller_user_id=actor_user_id,
        payload=req,
        settings=settings,
        redis_client=redis_client,
        connection_manager=connection_manager,
        cache_manager=MCPCacheManager(redis_client),
        telemetry=telemetry,
        request_id=request_id,
    )
    if response.status != MCPExecutionStatus.SUCCESS or response.result is None:
        raise AppException(
            "MCP Gateway did not return a usable payload for processing",
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="processing_empty_gateway_response",
        )
    if response.retrieved_at.tzinfo is None:
        response.retrieved_at = response.retrieved_at.replace(tzinfo=UTC)
    return response
