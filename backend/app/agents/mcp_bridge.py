"""Scoped MCP Gateway adapter enforcing Phase 4 authorization and RLS re-binding."""

from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import AgentExecutionError
from app.core.config import Settings
from app.core.errors import AppException
from app.core.orchestration_types import AgentType, OrchestrationFailureCategory
from app.db.session import set_db_tenant_context
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.engine import GuardrailsEngine
from app.mcp.cache import MCPCacheManager
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.schemas.mcp import MCPExecuteRequest, MCPExecuteResponse
from app.services.mcp_execution_service import execute_mcp_tool
from app.services.mcp_gateway_service import is_restricted_investment_committee_agent


class AgentMCPBridge:
    """Controlled gateway adapter linking agent runtime to Phase 4 MCP tool execution."""

    def __init__(
        self,
        *,
        db: AsyncSession,
        workspace_id: UUID,
        caller_user_id: UUID,
        agent_type: AgentType,
        allowed_tool_names: tuple[str, ...],
        is_restricted_external_tools: bool,
        settings: Settings,
        redis_client: aioredis.Redis | None,
        connection_manager: MCPConnectionManager | None,
        cache_manager: MCPCacheManager | None,
        telemetry: MCPTelemetryRegistry | None,
        correlation_id: str | None = None,
    ) -> None:
        self.db = db
        self.workspace_id = workspace_id
        self.caller_user_id = caller_user_id
        self.agent_type = agent_type
        self.allowed_tool_names = set(allowed_tool_names)
        self.is_restricted_external_tools = is_restricted_external_tools
        self.settings = settings
        self.redis_client = redis_client
        self.connection_manager = connection_manager or MCPConnectionManager(settings)
        self.cache_manager = cache_manager or MCPCacheManager(redis_client)
        self.telemetry = telemetry or MCPTelemetryRegistry()
        self.correlation_id = correlation_id

    async def invoke_tool(
        self,
        *,
        server_id: UUID,
        tool_name: str | None = None,
        tool_id: UUID | None = None,
        arguments: dict[str, Any] | None = None,
        bypass_cache: bool = False,
    ) -> MCPExecuteResponse:
        """Invoke an approved workspace MCP tool on behalf of an authorized agent."""
        agent_identity = str(self.agent_type)
        guard_engine = GuardrailsEngine()
        guard_ctx = GuardrailContext(
            workspace_id=self.workspace_id,
            user_id=self.caller_user_id,
            agent_type=self.agent_type,
            allowed_tool_names=tuple(sorted(self.allowed_tool_names)),
            is_restricted_external_tools=self.is_restricted_external_tools,
        )
        pre_guard = guard_engine.check_execution(guard_ctx, tool_name=tool_name or "__mcp_tool__")
        if not pre_guard.allowed or is_restricted_investment_committee_agent(agent_identity):
            raise AgentExecutionError(
                pre_guard.blocking_violations[0].message
                if pre_guard.blocking_violations
                else f"Agent {agent_identity} is denied external MCP tool execution",
                category=OrchestrationFailureCategory.AUTHORIZATION_ERROR,
            )

        request_payload = MCPExecuteRequest(
            server_id=server_id,
            tool_id=tool_id,
            tool_name=tool_name,
            agent_identity=agent_identity,
            arguments=arguments or {},
            bypass_cache=bypass_cache,
            correlation_id=self.correlation_id,
        )
        try:
            response = await execute_mcp_tool(
                self.db,
                workspace_id=self.workspace_id,
                caller_user_id=self.caller_user_id,
                payload=request_payload,
                settings=self.settings,
                redis_client=self.redis_client,
                connection_manager=self.connection_manager,
                cache_manager=self.cache_manager,
                telemetry=self.telemetry,
                request_id=self.correlation_id,
            )
        except AppException as exc:
            category = (
                OrchestrationFailureCategory.AUTHORIZATION_ERROR
                if exc.status_code in (401, 403)
                else OrchestrationFailureCategory.TOOL_EXECUTION_ERROR
            )
            raise AgentExecutionError(
                exc.message,
                category=category,
                details={"status_code": exc.status_code, "code": exc.code},
            ) from exc
        finally:
            # Phase 4 execute_mcp_tool commits internally, clearing SET LOCAL tenant GUC.
            await set_db_tenant_context(
                self.db,
                user_id=self.caller_user_id,
                workspace_id=self.workspace_id,
            )
        post_guard = guard_engine.check_execution(guard_ctx, retrieved_payload=response.result)
        if post_guard.warnings:
            response.untrusted_content_flagged = True
        return response
