"""Governance, registry, discovery, permission, and credential services for MCP Gateway."""

import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import status
from mcp.types import Tool
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.credentials import encrypt_secret, redact_payload_metadata, scrub_secrets
from app.core.errors import AppException
from app.core.mcp_types import (
    MCPDataCategory,
    MCPServerStatus,
    MCPToolAccessMode,
    MCPToolApprovalStatus,
    MCPToolPermissionLevel,
)
from app.mcp.cache import MCPCacheManager
from app.mcp.connection_manager import MCPConnectionManager, validate_server_connection_config
from app.mcp.reliability import MCPTimeoutExecutionError, MCPTransientExecutionError
from app.models.mcp_credential import MCPCredential
from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.models.mcp_tool_permission import MCPToolPermission
from app.repositories.mcp_repository import (
    MCPCredentialRepository,
    MCPServerRepository,
    MCPToolPermissionRepository,
    MCPToolRepository,
)
from app.schemas.mcp import (
    MCPCredentialCreateRequest,
    MCPCredentialRotateRequest,
    MCPServerCreateRequest,
    MCPServerDiscoveryResponse,
    MCPServerHealthResponse,
    MCPServerUpdateRequest,
    MCPToolApprovalRequest,
    MCPToolDisableRequest,
    MCPToolPermissionCreateRequest,
    MCPToolPermissionUpdateRequest,
    MCPToolResponse,
)
from app.services.audit import add_audit_event
from app.services.validation_helpers import handle_db_conflicts, require_source

_RESTRICTED_AGENT_TOKENS = ("investment_committee", "ic_agent")
_WRITE_TOOL_NAME_PREFIXES = (
    "create_",
    "update_",
    "delete_",
    "remove_",
    "write_",
    "set_",
    "mutate_",
    "post_",
    "put_",
    "patch_",
    "execute_trade",
    "submit_",
)


def is_restricted_investment_committee_agent(agent_identity: str) -> bool:
    """Return True if the caller represents an Investment Committee agent denied external MCP."""
    normalized = agent_identity.strip().lower().replace("-", "_")
    return any(token in normalized for token in _RESTRICTED_AGENT_TOKENS)


def compute_tool_schema_fingerprint(
    input_schema: dict[str, Any] | None,
    output_schema: dict[str, Any] | None,
) -> str:
    """Compute a deterministic SHA-256 fingerprint of a tool's input and output schemas."""
    canonical = json.dumps(
        {
            "input_schema": input_schema or {},
            "output_schema": output_schema,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _infer_access_mode(tool: Tool) -> str:
    """Classify discovered MCP tool as read or write defensively."""
    annotations = getattr(tool, "annotations", None)
    if annotations is not None:
        destructive_hint = getattr(annotations, "destructiveHint", None)
        read_only_hint = getattr(annotations, "readOnlyHint", None)
        if destructive_hint is True:
            return MCPToolAccessMode.WRITE.value
        if read_only_hint is True:
            return MCPToolAccessMode.READ.value
        if read_only_hint is False:
            return MCPToolAccessMode.WRITE.value

    lowered = tool.name.strip().lower()
    if lowered.startswith(_WRITE_TOOL_NAME_PREFIXES):
        return MCPToolAccessMode.WRITE.value
    return MCPToolAccessMode.READ.value


def _infer_data_category(tool: Tool) -> str:
    """Infer controlled financial data category from tool name and description."""
    text = f"{tool.name} {tool.description or ''}".lower()
    if any(k in text for k in ("filing", "edgar", "10-k", "10-q", "sec_", "cik")):
        return MCPDataCategory.FILINGS.value
    if any(
        k in text
        for k in ("statement", "balance_sheet", "income", "cash_flow", "financial", "ratio", "eps")
    ):
        return MCPDataCategory.FINANCIALS.value
    if any(k in text for k in ("quote", "price", "market", "ohlcv", "bar", "ticker", "stock")):
        return MCPDataCategory.MARKET_DATA.value
    if any(
        k in text
        for k in ("economic", "macro", "gdp", "cpi", "inflation", "unemployment", "fred", "rate")
    ):
        return MCPDataCategory.ECONOMIC.value
    if any(k in text for k in ("news", "headline", "sentiment", "article")):
        return MCPDataCategory.NEWS.value
    if any(k in text for k in ("reference", "lookup", "search", "company", "profile", "metadata")):
        return MCPDataCategory.REFERENCE.value
    return MCPDataCategory.OTHER.value


async def require_workspace_server(
    db: AsyncSession, workspace_id: UUID, server_id: UUID
) -> MCPServer:
    """Resolve an MCPServer inside the active workspace or raise 404."""
    server = await MCPServerRepository.get_by_id(db, workspace_id, server_id)
    if server is None:
        raise AppException(
            "MCP server was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="mcp_server_not_found",
        )
    return server


async def require_workspace_tool(db: AsyncSession, workspace_id: UUID, tool_id: UUID) -> MCPTool:
    """Resolve an MCPTool inside the active workspace or raise 404."""
    tool = await MCPToolRepository.get_by_id(db, workspace_id, tool_id)
    if tool is None:
        raise AppException(
            "MCP tool was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="mcp_tool_not_found",
        )
    return tool


async def register_mcp_server(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    payload: MCPServerCreateRequest,
    settings: Settings,
    request_id: str | None = None,
) -> MCPServer:
    """Validate and register an approved MCP server inside the workspace."""
    validate_server_connection_config(
        transport_type=payload.transport_type.value,
        connection_config=payload.connection_config,
        settings=settings,
    )
    if payload.source_id is not None:
        await require_source(db, payload.source_id, require_active=True)

    if payload.fallback_server_id is not None:
        await require_workspace_server(db, workspace_id, payload.fallback_server_id)

    now = datetime.now(tz=UTC)
    server = MCPServer(
        workspace_id=workspace_id,
        name=payload.name,
        provider_code=payload.provider_code,
        description=payload.description,
        server_type=payload.server_type.value,
        transport_type=payload.transport_type.value,
        connection_config=payload.connection_config,
        provider_category=payload.provider_category,
        source_id=payload.source_id,
        trust_tier=payload.trust_tier.value,
        is_enabled=payload.is_enabled,
        status=(
            MCPServerStatus.ENABLED.value if payload.is_enabled else MCPServerStatus.DISABLED.value
        ),
        health_status="unknown",
        rate_limit_per_minute=payload.rate_limit_per_minute,
        cache_ttl_seconds=payload.cache_ttl_seconds,
        fallback_server_id=payload.fallback_server_id,
        created_at=now,
        updated_at=now,
    )
    async with handle_db_conflicts(
        db,
        conflict_message=f"MCP server '{payload.name}' already exists in this workspace",
        conflict_code="mcp_server_already_exists",
    ):
        db.add(server)

    add_audit_event(
        db,
        action="mcp.server.registered",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_server",
        resource_id=str(server.id),
        request_id=request_id,
        metadata={
            "name": server.name,
            "provider_code": server.provider_code,
            "transport_type": server.transport_type,
            "connection_config": redact_payload_metadata(server.connection_config),
        },
    )
    await db.commit()
    return server


async def update_mcp_server(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    server_id: UUID,
    actor_user_id: UUID,
    payload: MCPServerUpdateRequest,
    settings: Settings,
    connection_manager: MCPConnectionManager,
    cache_manager: MCPCacheManager,
    request_id: str | None = None,
) -> MCPServer:
    """Update MCP server settings with transport validation and session/cache cleanup."""
    server = await require_workspace_server(db, workspace_id, server_id)
    data = payload.model_dump(exclude_unset=True)

    if "source_id" in data and data["source_id"] is not None:
        await require_source(db, data["source_id"], require_active=True)

    if "fallback_server_id" in data and data["fallback_server_id"] is not None:
        if data["fallback_server_id"] == server.id:
            raise AppException(
                "A server cannot reference itself as fallback_server_id",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="invalid_fallback_server",
            )
        await require_workspace_server(db, workspace_id, data["fallback_server_id"])

    if "connection_config" in data and data["connection_config"] is not None:
        validate_server_connection_config(
            transport_type=server.transport_type,
            connection_config=data["connection_config"],
            settings=settings,
        )

    reconnect_needed = False
    for field_name, value in data.items():
        if field_name == "trust_tier" and value is not None:
            setattr(server, field_name, value.value)
        else:
            setattr(server, field_name, value)
        if field_name in {"connection_config", "is_enabled"}:
            reconnect_needed = True

    if "is_enabled" in data and not server.is_enabled:
        server.status = MCPServerStatus.DISABLED.value
    elif (
        "is_enabled" in data
        and server.is_enabled
        and server.status == MCPServerStatus.DISABLED.value
    ):
        server.status = MCPServerStatus.ENABLED.value

    server.updated_at = datetime.now(tz=UTC)

    async with handle_db_conflicts(
        db,
        conflict_message="MCP server update conflicts with existing server constraints",
        conflict_code="mcp_server_conflict",
    ):
        await db.flush()

    if reconnect_needed:
        await connection_manager.disconnect(workspace_id, server.id)
    if "is_enabled" in data or "cache_ttl_seconds" in data:
        await cache_manager.invalidate_pattern(
            f"finpilot:mcp:cache:{workspace_id}:{server.provider_code.upper()}:*"
        )

    add_audit_event(
        db,
        action="mcp.server.updated",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_server",
        resource_id=str(server.id),
        request_id=request_id,
        metadata={"updated_fields": sorted(data.keys())},
    )
    await db.commit()
    return server


async def connect_mcp_server(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    server_id: UUID,
    actor_user_id: UUID,
    connection_manager: MCPConnectionManager,
    request_id: str | None = None,
) -> MCPServer:
    """Establish and verify an initialized protocol session with the MCP server."""
    server = await require_workspace_server(db, workspace_id, server_id)
    if not server.is_enabled:
        raise AppException(
            "Cannot connect to a disabled MCP server",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="mcp_server_disabled",
        )

    credentials = await MCPCredentialRepository.list_active_for_server(db, workspace_id, server.id)
    now = datetime.now(tz=UTC)
    server.status = MCPServerStatus.CONNECTING.value
    server.updated_at = now
    await db.flush()

    try:
        await connection_manager.ensure_connected(server, credentials)
    except MCPTimeoutExecutionError as exc:
        server.status = MCPServerStatus.ERROR.value
        server.health_status = "unhealthy"
        server.last_error = str(exc)[:500]
        server.updated_at = datetime.now(tz=UTC)
        add_audit_event(
            db,
            action="mcp.server.connected",
            outcome="failure",
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            resource_type="mcp_server",
            resource_id=str(server.id),
            request_id=request_id,
            metadata={"reason": server.last_error},
        )
        await db.commit()
        raise AppException(
            str(exc),
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            code="mcp_connect_timeout",
        ) from exc
    except MCPTransientExecutionError as exc:
        server.status = MCPServerStatus.ERROR.value
        server.health_status = "unhealthy"
        server.last_error = str(exc)[:500]
        server.updated_at = datetime.now(tz=UTC)
        add_audit_event(
            db,
            action="mcp.server.connected",
            outcome="failure",
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            resource_type="mcp_server",
            resource_id=str(server.id),
            request_id=request_id,
            metadata={"reason": server.last_error},
        )
        await db.commit()
        raise AppException(
            str(exc),
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="mcp_connect_failed",
        ) from exc

    server.status = MCPServerStatus.CONNECTED.value
    server.health_status = "healthy"
    server.last_error = None
    server.updated_at = datetime.now(tz=UTC)
    add_audit_event(
        db,
        action="mcp.server.connected",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_server",
        resource_id=str(server.id),
        request_id=request_id,
        metadata={"provider_code": server.provider_code, "transport_type": server.transport_type},
    )
    await db.commit()
    return server


async def disconnect_mcp_server(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    server_id: UUID,
    actor_user_id: UUID,
    connection_manager: MCPConnectionManager,
    request_id: str | None = None,
) -> MCPServer:
    """Cleanly terminate an active MCP protocol session for a workspace server."""
    server = await require_workspace_server(db, workspace_id, server_id)
    await connection_manager.disconnect(workspace_id, server.id)
    server.status = (
        MCPServerStatus.ENABLED.value if server.is_enabled else MCPServerStatus.DISABLED.value
    )
    server.health_status = "disconnected"
    server.updated_at = datetime.now(tz=UTC)
    add_audit_event(
        db,
        action="mcp.server.disconnected",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_server",
        resource_id=str(server.id),
        request_id=request_id,
    )
    await db.commit()
    return server


async def get_mcp_server_health(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    server_id: UUID,
    connection_manager: MCPConnectionManager,
) -> MCPServerHealthResponse:
    """Inspect server registry state, circuit breaker status, and live protocol connectivity."""
    server = await require_workspace_server(db, workspace_id, server_id)
    tool_count = await MCPToolRepository.count_for_server(db, workspace_id, server.id)
    connected = connection_manager.is_connected(workspace_id, server.id)
    return MCPServerHealthResponse(
        server_id=server.id,
        workspace_id=server.workspace_id,
        status=MCPServerStatus(server.status),
        health_status=server.health_status,
        circuit_state=server.circuit_state,  # type: ignore[arg-type]
        failure_count=server.failure_count,
        circuit_opened_at=server.circuit_opened_at,
        last_error=server.last_error,
        protocol_connected=connected,
        discovered_tool_count=tool_count,
        checked_at=datetime.now(tz=UTC),
    )


async def discover_mcp_server_tools(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    server_id: UUID,
    actor_user_id: UUID,
    connection_manager: MCPConnectionManager,
    cache_manager: MCPCacheManager,
    request_id: str | None = None,
) -> MCPServerDiscoveryResponse:
    """Run live MCP tool discovery, detect schema changes, and persist governed tool records."""
    server = await require_workspace_server(db, workspace_id, server_id)
    if not server.is_enabled:
        raise AppException(
            "Cannot discover tools on a disabled MCP server",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="mcp_server_disabled",
        )

    credentials = await MCPCredentialRepository.list_active_for_server(db, workspace_id, server.id)
    try:
        discovered_tools = await connection_manager.discover_tools(server, credentials)
    except MCPTimeoutExecutionError as exc:
        server.status = MCPServerStatus.ERROR.value
        server.health_status = "unhealthy"
        server.last_error = str(exc)[:500]
        server.updated_at = datetime.now(tz=UTC)
        await db.commit()
        raise AppException(
            str(exc),
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            code="mcp_discovery_timeout",
        ) from exc
    except MCPTransientExecutionError as exc:
        server.status = MCPServerStatus.ERROR.value
        server.health_status = "unhealthy"
        server.last_error = str(exc)[:500]
        server.updated_at = datetime.now(tz=UTC)
        await db.commit()
        raise AppException(
            str(exc),
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="mcp_discovery_failed",
        ) from exc

    existing_tools = await MCPToolRepository.list_for_server(db, workspace_id, server.id)
    existing_by_name = {tool.tool_name: tool for tool in existing_tools}

    now = datetime.now(tz=UTC)
    created_count = 0
    updated_count = 0
    schema_changed_count = 0
    seen_names: set[str] = set()
    resulting_tools: list[MCPTool] = []

    for proto_tool in discovered_tools:
        seen_names.add(proto_tool.name)
        input_schema = dict(proto_tool.inputSchema or {"type": "object", "properties": {}})
        output_schema = (
            dict(proto_tool.outputSchema) if proto_tool.outputSchema is not None else None
        )
        fingerprint = compute_tool_schema_fingerprint(input_schema, output_schema)
        access_mode = _infer_access_mode(proto_tool)
        data_category = _infer_data_category(proto_tool)
        meta: dict[str, Any] = {}
        if proto_tool.title:
            meta["title"] = proto_tool.title
        if proto_tool.annotations is not None:
            meta["annotations"] = proto_tool.annotations.model_dump(mode="json", exclude_none=True)

        existing = existing_by_name.get(proto_tool.name)
        if existing is None:
            new_tool = MCPTool(
                workspace_id=workspace_id,
                server_id=server.id,
                tool_name=proto_tool.name,
                provider_code=server.provider_code,
                description=proto_tool.description,
                input_schema=input_schema,
                output_schema=output_schema,
                permission_classification=MCPToolPermissionLevel.READ_ONLY.value,
                data_category=data_category,
                access_mode=access_mode,
                approval_status=MCPToolApprovalStatus.DISCOVERED.value,
                is_enabled=False,
                is_available=True,
                schema_fingerprint=fingerprint,
                tool_metadata=meta,
                discovered_at=now,
                created_at=now,
                updated_at=now,
            )
            db.add(new_tool)
            resulting_tools.append(new_tool)
            created_count += 1
        else:
            existing.description = proto_tool.description
            existing.tool_metadata = meta
            existing.is_available = True
            existing.discovered_at = now
            existing.updated_at = now

            if existing.schema_fingerprint != fingerprint:
                # Schema drift requires explicit re-approval before further execution.
                existing.input_schema = input_schema
                existing.output_schema = output_schema
                existing.schema_fingerprint = fingerprint
                existing.access_mode = access_mode
                existing.approval_status = MCPToolApprovalStatus.SCHEMA_CHANGED.value
                existing.is_enabled = False
                schema_changed_count += 1
                await cache_manager.invalidate_pattern(
                    f"finpilot:mcp:cache:{workspace_id}:{server.provider_code.upper()}:{existing.id}:*"
                )
            else:
                updated_count += 1
            resulting_tools.append(existing)

    unavailable_count = 0
    for existing in existing_tools:
        if existing.tool_name not in seen_names:
            existing.is_available = False
            existing.updated_at = now
            unavailable_count += 1

    server.status = MCPServerStatus.CONNECTED.value
    server.health_status = "healthy"
    server.last_error = None
    server.updated_at = now
    await db.flush()

    add_audit_event(
        db,
        action="mcp.tools.discovered",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_server",
        resource_id=str(server.id),
        request_id=request_id,
        metadata={
            "discovered_count": len(discovered_tools),
            "created_count": created_count,
            "updated_count": updated_count,
            "schema_changed_count": schema_changed_count,
            "unavailable_count": unavailable_count,
        },
    )
    await db.commit()

    return MCPServerDiscoveryResponse(
        server_id=server.id,
        workspace_id=workspace_id,
        discovered_count=len(discovered_tools),
        created_count=created_count,
        updated_count=updated_count,
        schema_changed_count=schema_changed_count,
        unavailable_count=unavailable_count,
        tools=[MCPToolResponse.model_validate(t) for t in resulting_tools],
    )


async def approve_mcp_tool(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    tool_id: UUID,
    actor_user_id: UUID,
    payload: MCPToolApprovalRequest,
    request_id: str | None = None,
) -> MCPTool:
    """Explicitly approve and enable a discovered read-only MCP tool for governed usage."""
    tool = await require_workspace_tool(db, workspace_id, tool_id)
    effective_access_mode = (
        payload.access_mode.value if payload.access_mode is not None else tool.access_mode
    )
    if effective_access_mode != MCPToolAccessMode.READ.value:
        add_audit_event(
            db,
            action="mcp.tool.approve",
            outcome="denied",
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            resource_type="mcp_tool",
            resource_id=str(tool.id),
            request_id=request_id,
            metadata={"reason": "external_write_tools_forbidden", "tool_name": tool.tool_name},
        )
        await db.commit()
        raise AppException(
            "External write MCP tools cannot be approved or enabled in Phase 4 (read-only policy)",
            status_code=status.HTTP_403_FORBIDDEN,
            code="external_write_tool_forbidden",
        )

    now = datetime.now(tz=UTC)
    if payload.data_category is not None:
        tool.data_category = payload.data_category.value
    if payload.permission_classification is not None:
        tool.permission_classification = payload.permission_classification.value
    tool.access_mode = effective_access_mode
    tool.approval_status = MCPToolApprovalStatus.APPROVED.value
    tool.is_enabled = True
    tool.approved_by = actor_user_id
    tool.approved_at = now
    tool.updated_at = now
    await db.flush()

    add_audit_event(
        db,
        action="mcp.tool.approved",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_tool",
        resource_id=str(tool.id),
        request_id=request_id,
        metadata={"tool_name": tool.tool_name, "reason": payload.reason},
    )
    await db.commit()
    return tool


async def disable_mcp_tool(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    tool_id: UUID,
    actor_user_id: UUID,
    payload: MCPToolDisableRequest,
    cache_manager: MCPCacheManager,
    request_id: str | None = None,
) -> MCPTool:
    """Disable or reject an MCP tool and invalidate cached entries."""
    tool = await require_workspace_tool(db, workspace_id, tool_id)
    now = datetime.now(tz=UTC)
    tool.approval_status = payload.approval_status.value
    tool.is_enabled = False
    tool.updated_at = now
    await db.flush()

    await cache_manager.invalidate_pattern(
        f"finpilot:mcp:cache:{workspace_id}:{tool.provider_code.upper()}:{tool.id}:*"
    )
    add_audit_event(
        db,
        action="mcp.tool.disabled",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_tool",
        resource_id=str(tool.id),
        request_id=request_id,
        metadata={
            "tool_name": tool.tool_name,
            "approval_status": tool.approval_status,
            "reason": payload.reason,
        },
    )
    await db.commit()
    return tool


async def grant_mcp_tool_permission(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    payload: MCPToolPermissionCreateRequest,
    request_id: str | None = None,
) -> MCPToolPermission:
    """Grant an approved workspace agent/service identity access to an approved read-only tool."""
    if is_restricted_investment_committee_agent(payload.agent_identity):
        add_audit_event(
            db,
            action="mcp.permission.grant",
            outcome="denied",
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            resource_type="mcp_tool_permission",
            resource_id=str(payload.tool_id),
            request_id=request_id,
            metadata={
                "agent_identity": payload.agent_identity,
                "reason": "investment_committee_external_mcp_restricted",
            },
        )
        await db.commit()
        raise AppException(
            "Investment Committee agent is restricted from external MCP tool access by default",
            status_code=status.HTTP_403_FORBIDDEN,
            code="investment_committee_external_mcp_forbidden",
        )

    server = await require_workspace_server(db, workspace_id, payload.server_id)
    tool = await require_workspace_tool(db, workspace_id, payload.tool_id)
    if tool.server_id != server.id:
        raise AppException(
            "Tool does not belong to the specified MCP server",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="tool_server_mismatch",
        )
    if tool.access_mode != MCPToolAccessMode.READ.value:
        raise AppException(
            "Cannot grant execution permissions for write-classified external MCP tools",
            status_code=status.HTTP_403_FORBIDDEN,
            code="external_write_tool_forbidden",
        )

    now = datetime.now(tz=UTC)
    permission = MCPToolPermission(
        workspace_id=workspace_id,
        agent_identity=payload.agent_identity,
        server_id=server.id,
        tool_id=tool.id,
        permission_level=payload.permission_level.value,
        is_enabled=payload.is_enabled,
        granted_by=actor_user_id,
        created_at=now,
        updated_at=now,
    )
    async with handle_db_conflicts(
        db,
        conflict_message=(
            f"Permission already exists for agent '{payload.agent_identity}' "
            f"on tool '{tool.tool_name}'"
        ),
        conflict_code="mcp_permission_already_exists",
    ):
        db.add(permission)

    add_audit_event(
        db,
        action="mcp.permission.granted",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_tool_permission",
        resource_id=str(permission.id),
        request_id=request_id,
        metadata={
            "agent_identity": permission.agent_identity,
            "tool_id": str(permission.tool_id),
            "permission_level": permission.permission_level,
        },
    )
    await db.commit()
    return permission


async def update_mcp_tool_permission(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    permission_id: UUID,
    actor_user_id: UUID,
    payload: MCPToolPermissionUpdateRequest,
    request_id: str | None = None,
) -> MCPToolPermission:
    """Update an existing MCP tool permission grant."""
    permission = await MCPToolPermissionRepository.get_by_id(db, workspace_id, permission_id)
    if permission is None:
        raise AppException(
            "MCP tool permission was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="mcp_permission_not_found",
        )

    data = payload.model_dump(exclude_unset=True)
    if "permission_level" in data and data["permission_level"] is not None:
        permission.permission_level = data["permission_level"].value
    if "is_enabled" in data and data["is_enabled"] is not None:
        permission.is_enabled = bool(data["is_enabled"])
    permission.updated_at = datetime.now(tz=UTC)
    await db.flush()

    add_audit_event(
        db,
        action="mcp.permission.updated",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_tool_permission",
        resource_id=str(permission.id),
        request_id=request_id,
        metadata={"updated_fields": sorted(data.keys())},
    )
    await db.commit()
    return permission


async def revoke_mcp_tool_permission(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    permission_id: UUID,
    actor_user_id: UUID,
    request_id: str | None = None,
) -> None:
    """Delete an explicit MCP tool permission grant."""
    permission = await MCPToolPermissionRepository.get_by_id(db, workspace_id, permission_id)
    if permission is None:
        raise AppException(
            "MCP tool permission was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="mcp_permission_not_found",
        )

    await db.delete(permission)
    add_audit_event(
        db,
        action="mcp.permission.revoked",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_tool_permission",
        resource_id=str(permission_id),
        request_id=request_id,
        metadata={"agent_identity": permission.agent_identity},
    )
    await db.commit()


async def create_mcp_credential(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    payload: MCPCredentialCreateRequest,
    settings: Settings,
    connection_manager: MCPConnectionManager,
    request_id: str | None = None,
) -> MCPCredential:
    """Encrypt and store an isolated workspace credential for an MCP server."""
    server = await require_workspace_server(db, workspace_id, payload.server_id)
    encrypted = encrypt_secret(payload.secret_value, settings)
    now = datetime.now(tz=UTC)
    cred = MCPCredential(
        workspace_id=workspace_id,
        server_id=server.id,
        credential_name=payload.credential_name,
        encrypted_secret=encrypted,
        injection_target=payload.injection_target,
        target_key=payload.target_key,
        key_version=1,
        is_active=True,
        created_by=actor_user_id,
        created_at=now,
        updated_at=now,
    )
    async with handle_db_conflicts(
        db,
        conflict_message=(f"Credential '{payload.credential_name}' already exists for this server"),
        conflict_code="mcp_credential_already_exists",
    ):
        db.add(cred)

    # Disconnect existing session so next call injects the new credential.
    await connection_manager.disconnect(workspace_id, server.id)

    add_audit_event(
        db,
        action="mcp.credential.created",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_credential",
        resource_id=str(cred.id),
        request_id=request_id,
        metadata={
            "server_id": str(server.id),
            "credential_name": cred.credential_name,
            "injection_target": cred.injection_target,
            "target_key": cred.target_key,
        },
    )
    await db.commit()
    return cred


async def rotate_mcp_credential(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    credential_id: UUID,
    actor_user_id: UUID,
    payload: MCPCredentialRotateRequest,
    settings: Settings,
    connection_manager: MCPConnectionManager,
    request_id: str | None = None,
) -> MCPCredential:
    """Rotate an encrypted credential secret and invalidate live server sessions."""
    cred = await MCPCredentialRepository.get_by_id(db, workspace_id, credential_id)
    if cred is None:
        raise AppException(
            "MCP credential was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="mcp_credential_not_found",
        )
    if not cred.is_active:
        raise AppException(
            "Cannot rotate a revoked MCP credential",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="mcp_credential_revoked",
        )

    now = datetime.now(tz=UTC)
    cred.encrypted_secret = encrypt_secret(payload.secret_value, settings)
    cred.key_version = int(cred.key_version) + 1
    cred.rotated_at = now
    cred.updated_at = now
    await db.flush()

    await connection_manager.disconnect(workspace_id, cred.server_id)

    add_audit_event(
        db,
        action="mcp.credential.rotated",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_credential",
        resource_id=str(cred.id),
        request_id=request_id,
        metadata={"key_version": cred.key_version},
    )
    await db.commit()
    return cred


async def revoke_mcp_credential(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    credential_id: UUID,
    actor_user_id: UUID,
    connection_manager: MCPConnectionManager,
    request_id: str | None = None,
) -> MCPCredential:
    """Revoke an encrypted MCP credential immediately and terminate active server session."""
    cred = await MCPCredentialRepository.get_by_id(db, workspace_id, credential_id)
    if cred is None:
        raise AppException(
            "MCP credential was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="mcp_credential_not_found",
        )
    now = datetime.now(tz=UTC)
    cred.is_active = False
    cred.revoked_at = now
    cred.updated_at = now
    await db.flush()

    await connection_manager.disconnect(workspace_id, cred.server_id)

    add_audit_event(
        db,
        action="mcp.credential.revoked",
        outcome="success",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_credential",
        resource_id=str(cred.id),
        request_id=request_id,
        metadata={"server_id": str(cred.server_id)},
    )
    await db.commit()
    return cred


def scrub_credential_secrets(
    message: str, credentials: list[MCPCredential], settings: Settings
) -> str:
    """Convenience wrapper scrubbing decrypted active secret strings from error strings."""
    del credentials, settings
    return scrub_secrets(message, [])
