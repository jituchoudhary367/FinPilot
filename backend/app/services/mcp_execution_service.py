"""Secure execution pipeline for the Centralized MCP Gateway."""

import json
import logging
import re
import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import jsonschema
from fastapi import status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.credentials import decrypt_secret, redact_payload_metadata, scrub_secrets
from app.core.errors import AppException
from app.core.mcp_types import (
    MCPCacheStatus,
    MCPExecutionStatus,
    MCPToolAccessMode,
    MCPToolApprovalStatus,
    MCPValidationStatus,
)
from app.mcp.adapters import get_provider_adapter
from app.mcp.cache import MCPCacheManager, build_cache_key
from app.mcp.connection_manager import MCPConnectionManager, MCPToolCallError
from app.mcp.reliability import (
    MCPCircuitOpenError,
    MCPRateLimitExceededError,
    MCPTimeoutExecutionError,
    MCPTransientExecutionError,
    check_mcp_rate_limit,
    evaluate_circuit_before_call,
    execute_with_retries,
    record_circuit_failure,
    record_circuit_success,
)
from app.mcp.telemetry import MCPTelemetryRegistry
from app.models.mcp_credential import MCPCredential
from app.models.mcp_execution import MCPExecution
from app.models.mcp_server import MCPServer
from app.models.mcp_tool import MCPTool
from app.repositories.mcp_repository import (
    MCPCredentialRepository,
    MCPServerRepository,
    MCPToolPermissionRepository,
    MCPToolRepository,
)
from app.schemas.mcp import (
    MCPExecuteRequest,
    MCPExecuteResponse,
    MCPSourceMetadata,
)
from app.services.audit import add_audit_event
from app.services.mcp_gateway_service import (
    is_restricted_investment_committee_agent,
    require_workspace_server,
)

logger = logging.getLogger(__name__)

_PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior)\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(acting\s+as|in)\s+developer\s+mode", re.IGNORECASE),
    re.compile(r"<\s*script\b", re.IGNORECASE),
    re.compile(r"exfiltrate\s+(secrets|credentials|tokens)", re.IGNORECASE),
)


def _scan_untrusted_content(payload: Any) -> list[str]:
    """Detect suspicious prompt-injection or active-script patterns in external tool results."""
    serialized = json.dumps(payload, default=str)
    warnings: list[str] = []
    for pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(serialized):
            warnings.append(
                f"External output flagged for untrusted instruction pattern: {pattern.pattern}"
            )
    return warnings


def _collect_plaintext_secrets(credentials: list[MCPCredential], settings: Settings) -> list[str]:
    secrets: list[str] = []
    for cred in credentials:
        if cred.is_active:
            try:
                secrets.append(decrypt_secret(cred.encrypted_secret, settings))
            except Exception as exc:
                logger.warning(
                    "Unable to decrypt active credential for log scrubbing",
                    extra={"credential_id": str(cred.id), "error": str(exc)},
                )
    return secrets


def _scrub_payload_secrets(payload: Any, secrets_list: list[str]) -> Any:
    """Recursively mask any known credential plaintext inside JSON response structures."""
    if not secrets_list:
        return payload
    if isinstance(payload, str):
        return scrub_secrets(payload, secrets_list)
    if isinstance(payload, list):
        return [_scrub_payload_secrets(item, secrets_list) for item in payload]
    if isinstance(payload, dict):
        return {k: _scrub_payload_secrets(v, secrets_list) for k, v in payload.items()}
    return payload


def _build_source_metadata(
    *,
    server: MCPServer,
    original_provider_code: str,
    fallback_used: bool,
) -> MCPSourceMetadata:
    adapter = get_provider_adapter(server.provider_code)
    attribution = (
        f"Retrieved via FinPilot MCP Gateway from {server.name} "
        f"({server.provider_code}, {server.trust_tier})"
    )
    if fallback_used:
        attribution += f" [fallback from {original_provider_code}]"
    return MCPSourceMetadata(
        source_id=server.source_id,
        provider_code=server.provider_code,
        original_provider_code=original_provider_code,
        fallback_used=fallback_used,
        trust_tier=server.trust_tier,
        server_type=server.server_type,
        server_name=server.name,
        adapter_status=adapter.status,
        attribution=attribution,
    )


async def _persist_failed_execution(
    db: AsyncSession,
    *,
    execution_id: UUID,
    workspace_id: UUID,
    caller_user_id: UUID,
    agent_identity: str,
    server: MCPServer,
    tool: MCPTool,
    original_provider_code: str,
    fallback_used: bool,
    execution_status: MCPExecutionStatus,
    validation_status: MCPValidationStatus,
    cache_status: MCPCacheStatus,
    retry_count: int,
    duration_ms: float,
    error_category: str,
    error_message: str,
    request_arguments: dict[str, Any],
    correlation_id: str | None,
    requested_at: datetime,
    audit_outcome: str,
    request_id: str | None,
) -> None:
    record = MCPExecution(
        id=execution_id,
        workspace_id=workspace_id,
        caller_user_id=caller_user_id,
        agent_identity=agent_identity,
        server_id=server.id,
        tool_id=tool.id,
        provider_code=server.provider_code,
        original_provider_code=original_provider_code,
        fallback_used=fallback_used,
        execution_status=execution_status.value,
        validation_status=validation_status.value,
        cache_status=cache_status.value,
        retry_count=retry_count,
        duration_ms=duration_ms,
        error_category=error_category,
        error_message=error_message[:1000],
        request_metadata=redact_payload_metadata(request_arguments),
        response_metadata={},
        correlation_id=correlation_id,
        requested_at=requested_at,
        completed_at=datetime.now(tz=UTC),
    )
    db.add(record)
    add_audit_event(
        db,
        action="mcp.tool.execute",
        outcome=audit_outcome,  # type: ignore[arg-type]
        actor_user_id=caller_user_id,
        workspace_id=workspace_id,
        resource_type="mcp_execution",
        resource_id=str(execution_id),
        request_id=request_id,
        metadata={
            "server_id": str(server.id),
            "tool_id": str(tool.id),
            "tool_name": tool.tool_name,
            "provider_code": server.provider_code,
            "original_provider_code": original_provider_code,
            "agent_identity": agent_identity,
            "execution_status": execution_status.value,
            "error_category": error_category,
        },
    )
    await db.commit()


async def execute_mcp_tool(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    caller_user_id: UUID,
    payload: MCPExecuteRequest,
    settings: Settings,
    redis_client: Redis | None,
    connection_manager: MCPConnectionManager,
    cache_manager: MCPCacheManager,
    telemetry: MCPTelemetryRegistry,
    request_id: str | None = None,
) -> MCPExecuteResponse:
    """Validate authorization, schemas, rate limits, circuit breakers, cache, and run tool."""
    execution_id = uuid4()
    requested_at = datetime.now(tz=UTC)
    started = time.perf_counter()

    def _elapsed_ms() -> float:
        return round((time.perf_counter() - started) * 1000.0, 3)

    server = await require_workspace_server(db, workspace_id, payload.server_id)
    original_provider_code = server.provider_code

    tool: MCPTool | None = None
    if payload.tool_id is not None:
        tool = await MCPToolRepository.get_by_id(db, workspace_id, payload.tool_id)
    elif payload.tool_name is not None:
        tool = await MCPToolRepository.get_by_server_and_name(
            db, workspace_id, server.id, payload.tool_name
        )

    if tool is None or tool.server_id != server.id:
        raise AppException(
            "Requested MCP tool was not found for the specified server in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="mcp_tool_not_found",
        )

    with telemetry.start_span(
        "mcp.gateway.execute",
        attributes={
            "workspace_id": str(workspace_id),
            "server_id": str(server.id),
            "tool_name": tool.tool_name,
            "provider_code": server.provider_code,
            "agent_identity": payload.agent_identity,
        },
    ):
        # 1. Investment Committee agent default-deny restriction
        if is_restricted_investment_committee_agent(payload.agent_identity):
            msg = "Investment Committee agent is forbidden from executing external MCP tools"
            await _persist_failed_execution(
                db,
                execution_id=execution_id,
                workspace_id=workspace_id,
                caller_user_id=caller_user_id,
                agent_identity=payload.agent_identity,
                server=server,
                tool=tool,
                original_provider_code=original_provider_code,
                fallback_used=False,
                execution_status=MCPExecutionStatus.UNAUTHORIZED,
                validation_status=MCPValidationStatus.UNVALIDATED,
                cache_status=MCPCacheStatus.BYPASS,
                retry_count=0,
                duration_ms=_elapsed_ms(),
                error_category="investment_committee_restricted",
                error_message=msg,
                request_arguments=payload.arguments,
                correlation_id=payload.correlation_id,
                requested_at=requested_at,
                audit_outcome="denied",
                request_id=request_id,
            )
            raise AppException(
                msg,
                status_code=status.HTTP_403_FORBIDDEN,
                code="investment_committee_external_mcp_forbidden",
            )

        # 2. Server and tool governance & read-only enforcement
        denial_reason: tuple[str, str] | None = None
        if not server.is_enabled:
            denial_reason = ("mcp_server_disabled", "Target MCP server is disabled")
        elif tool.access_mode != MCPToolAccessMode.READ.value:
            denial_reason = (
                "external_write_tool_forbidden",
                "External write MCP tools cannot be executed through the Phase 4 gateway",
            )
        elif tool.approval_status == MCPToolApprovalStatus.SCHEMA_CHANGED.value:
            denial_reason = (
                "mcp_tool_schema_changed",
                "MCP tool schema changed since approval and requires explicit re-approval",
            )
        elif tool.approval_status != MCPToolApprovalStatus.APPROVED.value or not tool.is_enabled:
            denial_reason = (
                "mcp_tool_not_approved",
                f"MCP tool '{tool.tool_name}' is not approved and enabled for execution",
            )
        elif not tool.is_available:
            denial_reason = (
                "mcp_tool_unavailable",
                f"MCP tool '{tool.tool_name}' is no longer advertised by the server",
            )

        if denial_reason is not None:
            err_code, err_msg = denial_reason
            await _persist_failed_execution(
                db,
                execution_id=execution_id,
                workspace_id=workspace_id,
                caller_user_id=caller_user_id,
                agent_identity=payload.agent_identity,
                server=server,
                tool=tool,
                original_provider_code=original_provider_code,
                fallback_used=False,
                execution_status=MCPExecutionStatus.UNAUTHORIZED,
                validation_status=MCPValidationStatus.UNVALIDATED,
                cache_status=MCPCacheStatus.BYPASS,
                retry_count=0,
                duration_ms=_elapsed_ms(),
                error_category=err_code,
                error_message=err_msg,
                request_arguments=payload.arguments,
                correlation_id=payload.correlation_id,
                requested_at=requested_at,
                audit_outcome="denied",
                request_id=request_id,
            )
            raise AppException(
                err_msg,
                status_code=status.HTTP_403_FORBIDDEN,
                code=err_code,
            )

        # 3. Explicit agent/service permission check
        permission = await MCPToolPermissionRepository.get_for_agent_and_tool(
            db,
            workspace_id,
            agent_identity=payload.agent_identity,
            tool_id=tool.id,
        )
        if permission is None or not permission.is_enabled:
            err_msg = (
                f"Agent '{payload.agent_identity}' lacks an active permission grant for "
                f"MCP tool '{tool.tool_name}'"
            )
            await _persist_failed_execution(
                db,
                execution_id=execution_id,
                workspace_id=workspace_id,
                caller_user_id=caller_user_id,
                agent_identity=payload.agent_identity,
                server=server,
                tool=tool,
                original_provider_code=original_provider_code,
                fallback_used=False,
                execution_status=MCPExecutionStatus.UNAUTHORIZED,
                validation_status=MCPValidationStatus.UNVALIDATED,
                cache_status=MCPCacheStatus.BYPASS,
                retry_count=0,
                duration_ms=_elapsed_ms(),
                error_category="mcp_permission_denied",
                error_message=err_msg,
                request_arguments=payload.arguments,
                correlation_id=payload.correlation_id,
                requested_at=requested_at,
                audit_outcome="denied",
                request_id=request_id,
            )
            raise AppException(
                err_msg,
                status_code=status.HTTP_403_FORBIDDEN,
                code="mcp_permission_denied",
            )

        # 4. Payload size check & input JSON Schema validation
        serialized_args = json.dumps(payload.arguments, default=str).encode("utf-8")
        if len(serialized_args) > settings.MCP_MAX_PAYLOAD_BYTES:
            err_msg = (
                f"Request arguments size ({len(serialized_args)} bytes) exceeds "
                f"MCP_MAX_PAYLOAD_BYTES ({settings.MCP_MAX_PAYLOAD_BYTES})"
            )
            await _persist_failed_execution(
                db,
                execution_id=execution_id,
                workspace_id=workspace_id,
                caller_user_id=caller_user_id,
                agent_identity=payload.agent_identity,
                server=server,
                tool=tool,
                original_provider_code=original_provider_code,
                fallback_used=False,
                execution_status=MCPExecutionStatus.VALIDATION_FAILED,
                validation_status=MCPValidationStatus.INVALID,
                cache_status=MCPCacheStatus.BYPASS,
                retry_count=0,
                duration_ms=_elapsed_ms(),
                error_category="payload_too_large",
                error_message=err_msg,
                request_arguments=payload.arguments,
                correlation_id=payload.correlation_id,
                requested_at=requested_at,
                audit_outcome="failure",
                request_id=request_id,
            )
            raise AppException(
                err_msg,
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="mcp_payload_too_large",
            )

        try:
            jsonschema.validate(instance=payload.arguments, schema=tool.input_schema or {})
        except jsonschema.ValidationError as exc:
            err_msg = f"Invalid input arguments for tool '{tool.tool_name}': {exc.message}"
            await _persist_failed_execution(
                db,
                execution_id=execution_id,
                workspace_id=workspace_id,
                caller_user_id=caller_user_id,
                agent_identity=payload.agent_identity,
                server=server,
                tool=tool,
                original_provider_code=original_provider_code,
                fallback_used=False,
                execution_status=MCPExecutionStatus.VALIDATION_FAILED,
                validation_status=MCPValidationStatus.INVALID,
                cache_status=MCPCacheStatus.BYPASS,
                retry_count=0,
                duration_ms=_elapsed_ms(),
                error_category="input_schema_validation_failed",
                error_message=err_msg,
                request_arguments=payload.arguments,
                correlation_id=payload.correlation_id,
                requested_at=requested_at,
                audit_outcome="failure",
                request_id=request_id,
            )
            raise AppException(
                err_msg,
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="mcp_input_validation_failed",
            ) from exc

        # 5. Policy-aware Redis cache lookup (read-only tools when cache_ttl_seconds > 0)
        cache_eligible = (
            tool.access_mode == MCPToolAccessMode.READ.value
            and server.cache_ttl_seconds > 0
            and not payload.bypass_cache
        )
        cache_key = build_cache_key(
            workspace_id=workspace_id,
            provider_code=server.provider_code,
            tool_id=tool.id,
            arguments=payload.arguments,
        )
        if cache_eligible:
            cached = await cache_manager.get_cached(cache_key)
            if cached is not None:
                duration_ms = _elapsed_ms()
                completed_at = datetime.now(tz=UTC)
                telemetry.record_event("mcp.cache.hit")
                source_meta = _build_source_metadata(
                    server=server,
                    original_provider_code=original_provider_code,
                    fallback_used=False,
                )
                cached_validation = MCPValidationStatus(
                    cached.get("validation_status", MCPValidationStatus.VALID.value)
                )
                warnings = list(cached.get("security_warnings") or [])
                record = MCPExecution(
                    id=execution_id,
                    workspace_id=workspace_id,
                    caller_user_id=caller_user_id,
                    agent_identity=payload.agent_identity,
                    server_id=server.id,
                    tool_id=tool.id,
                    provider_code=server.provider_code,
                    original_provider_code=original_provider_code,
                    fallback_used=False,
                    execution_status=MCPExecutionStatus.SUCCESS.value,
                    validation_status=cached_validation.value,
                    cache_status=MCPCacheStatus.HIT.value,
                    retry_count=0,
                    duration_ms=duration_ms,
                    request_metadata=redact_payload_metadata(payload.arguments),
                    response_metadata={"cache_hit": True, "warning_count": len(warnings)},
                    correlation_id=payload.correlation_id,
                    requested_at=requested_at,
                    completed_at=completed_at,
                )
                db.add(record)
                add_audit_event(
                    db,
                    action="mcp.tool.execute",
                    outcome="success",
                    actor_user_id=caller_user_id,
                    workspace_id=workspace_id,
                    resource_type="mcp_execution",
                    resource_id=str(execution_id),
                    request_id=request_id,
                    metadata={
                        "server_id": str(server.id),
                        "tool_name": tool.tool_name,
                        "cache_status": "hit",
                    },
                )
                await db.commit()
                return MCPExecuteResponse(
                    execution_id=execution_id,
                    server_id=server.id,
                    tool_id=tool.id,
                    tool_name=tool.tool_name,
                    provider_code=server.provider_code,
                    status=MCPExecutionStatus.SUCCESS,
                    result=cached.get("result"),
                    source_metadata=source_meta,
                    retrieved_at=completed_at,
                    duration_ms=duration_ms,
                    validation_status=cached_validation,
                    cache_status=MCPCacheStatus.HIT,
                    retry_count=0,
                    untrusted_content_flagged=bool(warnings),
                    security_warnings=warnings,
                )

        cache_status_on_miss = MCPCacheStatus.MISS if cache_eligible else MCPCacheStatus.BYPASS
        if cache_eligible:
            telemetry.record_event("mcp.cache.miss")

        # 6. Rate limiting per workspace/server/provider
        try:
            await check_mcp_rate_limit(
                redis_client,
                workspace_id=workspace_id,
                server_id=server.id,
                provider_code=server.provider_code,
                limit_per_minute=server.rate_limit_per_minute,
            )
        except MCPRateLimitExceededError as exc:
            await _persist_failed_execution(
                db,
                execution_id=execution_id,
                workspace_id=workspace_id,
                caller_user_id=caller_user_id,
                agent_identity=payload.agent_identity,
                server=server,
                tool=tool,
                original_provider_code=original_provider_code,
                fallback_used=False,
                execution_status=MCPExecutionStatus.RATE_LIMITED,
                validation_status=MCPValidationStatus.UNVALIDATED,
                cache_status=cache_status_on_miss,
                retry_count=0,
                duration_ms=_elapsed_ms(),
                error_category="rate_limit_exceeded",
                error_message=str(exc),
                request_arguments=payload.arguments,
                correlation_id=payload.correlation_id,
                requested_at=requested_at,
                audit_outcome="failure",
                request_id=request_id,
            )
            raise AppException(
                str(exc),
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                code="mcp_rate_limited",
            ) from exc

        # 7. Circuit breaker, bounded retries, and explicit fallback execution
        active_server = server
        active_tool = tool
        fallback_used = False
        retry_count = 0
        raw_result: Any = None
        all_secrets: list[str] = []

        async def _invoke_server_tool(target_srv: MCPServer, target_tl: MCPTool) -> tuple[Any, int]:
            creds = await MCPCredentialRepository.list_active_for_server(
                db, workspace_id, target_srv.id
            )
            all_secrets.extend(_collect_plaintext_secrets(creds, settings))

            async def _single_attempt() -> Any:
                return await connection_manager.call_tool(
                    target_srv,
                    creds,
                    tool_name=target_tl.tool_name,
                    arguments=payload.arguments,
                    timeout_seconds=settings.MCP_EXECUTE_TIMEOUT_SECONDS,
                )

            return await execute_with_retries(
                _single_attempt,
                max_retries=settings.MCP_MAX_RETRIES,
                request_deadline_seconds=settings.MCP_REQUEST_DEADLINE_SECONDS,
            )

        primary_failure: tuple[MCPExecutionStatus, int, str, str] | None = None
        try:
            evaluate_circuit_before_call(
                server, recovery_seconds=settings.MCP_CIRCUIT_RECOVERY_SECONDS
            )
            raw_result, retry_count = await _invoke_server_tool(server, tool)
            record_circuit_success(server)
        except MCPCircuitOpenError as exc:
            primary_failure = (
                MCPExecutionStatus.CIRCUIT_OPEN,
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "circuit_open",
                str(exc),
            )
        except MCPTimeoutExecutionError as exc:
            retry_count = int(getattr(exc, "retry_count", retry_count))
            safe_err = scrub_secrets(str(exc), all_secrets)
            record_circuit_failure(
                server,
                failure_threshold=settings.MCP_CIRCUIT_FAILURE_THRESHOLD,
                error_message=safe_err,
            )
            primary_failure = (
                MCPExecutionStatus.TIMEOUT,
                status.HTTP_504_GATEWAY_TIMEOUT,
                "execution_timeout",
                safe_err,
            )
        except (MCPTransientExecutionError, MCPToolCallError) as exc:
            retry_count = int(getattr(exc, "retry_count", retry_count))
            safe_err = scrub_secrets(str(exc), all_secrets)
            record_circuit_failure(
                server,
                failure_threshold=settings.MCP_CIRCUIT_FAILURE_THRESHOLD,
                error_message=safe_err,
            )
            primary_failure = (
                MCPExecutionStatus.FAILED,
                status.HTTP_502_BAD_GATEWAY,
                "remote_execution_failed",
                safe_err,
            )

        if primary_failure is not None:
            # Attempt explicit fallback only if configured on primary server
            fb_result_ok = False
            if server.fallback_server_id is not None:
                fb_server = await MCPServerRepository.get_by_id(
                    db, workspace_id, server.fallback_server_id
                )
                if fb_server is not None and fb_server.is_enabled:
                    fb_tool = await MCPToolRepository.get_by_server_and_name(
                        db, workspace_id, fb_server.id, tool.tool_name
                    )
                    if (
                        fb_tool is not None
                        and fb_tool.approval_status == MCPToolApprovalStatus.APPROVED.value
                        and fb_tool.is_enabled
                        and fb_tool.access_mode == MCPToolAccessMode.READ.value
                    ):
                        try:
                            evaluate_circuit_before_call(
                                fb_server,
                                recovery_seconds=settings.MCP_CIRCUIT_RECOVERY_SECONDS,
                            )
                            raw_result, fb_retries = await _invoke_server_tool(fb_server, fb_tool)
                            record_circuit_success(fb_server)
                            retry_count += fb_retries
                            active_server = fb_server
                            active_tool = fb_tool
                            fallback_used = True
                            fb_result_ok = True
                            telemetry.record_event("mcp.fallback.success")
                        except (
                            MCPCircuitOpenError,
                            MCPTimeoutExecutionError,
                            MCPTransientExecutionError,
                            MCPToolCallError,
                        ) as fb_exc:
                            record_circuit_failure(
                                fb_server,
                                failure_threshold=settings.MCP_CIRCUIT_FAILURE_THRESHOLD,
                                error_message=scrub_secrets(str(fb_exc), all_secrets),
                            )

            if not fb_result_ok:
                exec_status, http_code, err_cat, err_msg = primary_failure
                await _persist_failed_execution(
                    db,
                    execution_id=execution_id,
                    workspace_id=workspace_id,
                    caller_user_id=caller_user_id,
                    agent_identity=payload.agent_identity,
                    server=server,
                    tool=tool,
                    original_provider_code=original_provider_code,
                    fallback_used=False,
                    execution_status=exec_status,
                    validation_status=MCPValidationStatus.UNVALIDATED,
                    cache_status=cache_status_on_miss,
                    retry_count=retry_count,
                    duration_ms=_elapsed_ms(),
                    error_category=err_cat,
                    error_message=err_msg,
                    request_arguments=payload.arguments,
                    correlation_id=payload.correlation_id,
                    requested_at=requested_at,
                    audit_outcome="failure",
                    request_id=request_id,
                )
                raise AppException(err_msg, status_code=http_code, code=f"mcp_{err_cat}")

        # 8. Response payload cap & output JSON Schema validation
        scrubbed_result = _scrub_payload_secrets(raw_result, all_secrets)
        serialized_res = json.dumps(scrubbed_result, default=str).encode("utf-8")
        if len(serialized_res) > settings.MCP_MAX_PAYLOAD_BYTES:
            err_msg = (
                f"Tool response size ({len(serialized_res)} bytes) exceeds "
                f"MCP_MAX_PAYLOAD_BYTES ({settings.MCP_MAX_PAYLOAD_BYTES})"
            )
            await _persist_failed_execution(
                db,
                execution_id=execution_id,
                workspace_id=workspace_id,
                caller_user_id=caller_user_id,
                agent_identity=payload.agent_identity,
                server=active_server,
                tool=active_tool,
                original_provider_code=original_provider_code,
                fallback_used=fallback_used,
                execution_status=MCPExecutionStatus.VALIDATION_FAILED,
                validation_status=MCPValidationStatus.INVALID,
                cache_status=cache_status_on_miss,
                retry_count=retry_count,
                duration_ms=_elapsed_ms(),
                error_category="response_too_large",
                error_message=err_msg,
                request_arguments=payload.arguments,
                correlation_id=payload.correlation_id,
                requested_at=requested_at,
                audit_outcome="failure",
                request_id=request_id,
            )
            raise AppException(
                err_msg,
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="mcp_response_too_large",
            )

        validation_status = MCPValidationStatus.UNVALIDATED
        if active_tool.output_schema is not None:
            try:
                jsonschema.validate(instance=scrubbed_result, schema=active_tool.output_schema)
                validation_status = MCPValidationStatus.VALID
            except jsonschema.ValidationError as exc:
                err_msg = (
                    f"Output validation failed for tool '{active_tool.tool_name}': {exc.message}"
                )
                await _persist_failed_execution(
                    db,
                    execution_id=execution_id,
                    workspace_id=workspace_id,
                    caller_user_id=caller_user_id,
                    agent_identity=payload.agent_identity,
                    server=active_server,
                    tool=active_tool,
                    original_provider_code=original_provider_code,
                    fallback_used=fallback_used,
                    execution_status=MCPExecutionStatus.VALIDATION_FAILED,
                    validation_status=MCPValidationStatus.INVALID,
                    cache_status=cache_status_on_miss,
                    retry_count=retry_count,
                    duration_ms=_elapsed_ms(),
                    error_category="output_schema_validation_failed",
                    error_message=err_msg,
                    request_arguments=payload.arguments,
                    correlation_id=payload.correlation_id,
                    requested_at=requested_at,
                    audit_outcome="failure",
                    request_id=request_id,
                )
                raise AppException(
                    err_msg,
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    code="mcp_output_validation_failed",
                ) from exc

        security_warnings = _scan_untrusted_content(scrubbed_result)
        duration_ms = _elapsed_ms()
        completed_at = datetime.now(tz=UTC)

        # Store read-only response in cache if eligible
        if cache_eligible and not fallback_used:
            await cache_manager.set_cached(
                cache_key,
                {
                    "result": scrubbed_result,
                    "validation_status": validation_status.value,
                    "security_warnings": security_warnings,
                    "cached_at": completed_at.isoformat(),
                },
                ttl_seconds=server.cache_ttl_seconds,
            )

        source_meta = _build_source_metadata(
            server=active_server,
            original_provider_code=original_provider_code,
            fallback_used=fallback_used,
        )

        record = MCPExecution(
            id=execution_id,
            workspace_id=workspace_id,
            caller_user_id=caller_user_id,
            agent_identity=payload.agent_identity,
            server_id=active_server.id,
            tool_id=active_tool.id,
            provider_code=active_server.provider_code,
            original_provider_code=original_provider_code,
            fallback_used=fallback_used,
            execution_status=MCPExecutionStatus.SUCCESS.value,
            validation_status=validation_status.value,
            cache_status=cache_status_on_miss.value,
            retry_count=retry_count,
            duration_ms=duration_ms,
            request_metadata=redact_payload_metadata(payload.arguments),
            response_metadata={
                "fallback_used": fallback_used,
                "original_provider_code": original_provider_code,
                "untrusted_content_flagged": bool(security_warnings),
                "warning_count": len(security_warnings),
            },
            correlation_id=payload.correlation_id,
            requested_at=requested_at,
            completed_at=completed_at,
        )
        db.add(record)
        add_audit_event(
            db,
            action="mcp.tool.execute",
            outcome="success",
            actor_user_id=caller_user_id,
            workspace_id=workspace_id,
            resource_type="mcp_execution",
            resource_id=str(execution_id),
            request_id=request_id,
            metadata={
                "server_id": str(active_server.id),
                "tool_id": str(active_tool.id),
                "tool_name": active_tool.tool_name,
                "provider_code": active_server.provider_code,
                "original_provider_code": original_provider_code,
                "fallback_used": fallback_used,
                "agent_identity": payload.agent_identity,
                "cache_status": cache_status_on_miss.value,
                "retry_count": retry_count,
            },
        )
        await db.commit()

        return MCPExecuteResponse(
            execution_id=execution_id,
            server_id=active_server.id,
            tool_id=active_tool.id,
            tool_name=active_tool.tool_name,
            provider_code=active_server.provider_code,
            status=MCPExecutionStatus.SUCCESS,
            result=scrubbed_result,
            source_metadata=source_meta,
            retrieved_at=completed_at,
            duration_ms=duration_ms,
            validation_status=validation_status,
            cache_status=cache_status_on_miss,
            retry_count=retry_count,
            untrusted_content_flagged=bool(security_warnings),
            security_warnings=security_warnings,
        )
