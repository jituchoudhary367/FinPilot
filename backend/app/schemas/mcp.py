"""Pydantic request and response contracts for the Centralized MCP Gateway."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.credentials import redact_payload_metadata
from app.core.mcp_types import (
    MCPCacheStatus,
    MCPCircuitState,
    MCPDataCategory,
    MCPExecutionStatus,
    MCPServerStatus,
    MCPServerType,
    MCPToolAccessMode,
    MCPToolApprovalStatus,
    MCPToolPermissionLevel,
    MCPTransportType,
    MCPValidationStatus,
    ProviderIntegrationStatus,
)
from app.core.reference_data import TrustTier


class MCPServerCreateRequest(BaseModel):
    """Request payload for registering an MCP server in a workspace."""

    name: str = Field(min_length=2, max_length=120)
    provider_code: str = Field(min_length=2, max_length=64)
    description: str = Field(min_length=3, max_length=2000)
    server_type: MCPServerType
    transport_type: MCPTransportType
    connection_config: dict[str, Any] = Field(default_factory=dict)
    provider_category: str = Field(min_length=2, max_length=64)
    source_id: UUID | None = None
    trust_tier: TrustTier = TrustTier.TIER_2
    is_enabled: bool = True
    rate_limit_per_minute: int = Field(default=60, ge=1, le=10000)
    cache_ttl_seconds: int = Field(default=300, ge=0, le=86400)
    fallback_server_id: UUID | None = None

    @field_validator("name", "description", "provider_category")
    @classmethod
    def _strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("provider_code")
    @classmethod
    def _normalize_provider_code(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("provider_code cannot be blank")
        return cleaned


class MCPServerUpdateRequest(BaseModel):
    """Partial update payload for a registered workspace MCP server."""

    description: str | None = Field(default=None, min_length=3, max_length=2000)
    connection_config: dict[str, Any] | None = None
    provider_category: str | None = Field(default=None, min_length=2, max_length=64)
    source_id: UUID | None = None
    trust_tier: TrustTier | None = None
    is_enabled: bool | None = None
    rate_limit_per_minute: int | None = Field(default=None, ge=1, le=10000)
    cache_ttl_seconds: int | None = Field(default=None, ge=0, le=86400)
    fallback_server_id: UUID | None = None


class MCPServerResponse(BaseModel):
    """Sanitized MCP server response model (never returns secrets)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    name: str
    provider_code: str
    description: str
    server_type: MCPServerType
    transport_type: MCPTransportType
    connection_config: dict[str, Any]
    provider_category: str
    source_id: UUID | None
    trust_tier: TrustTier
    is_enabled: bool
    status: MCPServerStatus
    health_status: str
    circuit_state: MCPCircuitState
    failure_count: int
    circuit_opened_at: datetime | None
    rate_limit_per_minute: int
    cache_ttl_seconds: int
    fallback_server_id: UUID | None
    last_error: str | None
    created_at: datetime
    updated_at: datetime

    @field_validator("connection_config", mode="before")
    @classmethod
    def _redact_connection_config(cls, value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return redact_payload_metadata(value)
        return {}


class MCPServerHealthResponse(BaseModel):
    """Live health and connection status snapshot for an MCP server."""

    server_id: UUID
    workspace_id: UUID
    status: MCPServerStatus
    health_status: str
    circuit_state: MCPCircuitState
    failure_count: int
    circuit_opened_at: datetime | None
    last_error: str | None
    protocol_connected: bool
    discovered_tool_count: int
    checked_at: datetime


class MCPToolResponse(BaseModel):
    """Registered and governed MCP tool metadata response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    server_id: UUID
    tool_name: str
    provider_code: str
    description: str | None
    input_schema: dict[str, Any]
    output_schema: dict[str, Any] | None
    permission_classification: str
    data_category: MCPDataCategory
    access_mode: MCPToolAccessMode
    approval_status: MCPToolApprovalStatus
    is_enabled: bool
    is_available: bool
    schema_fingerprint: str
    tool_metadata: dict[str, Any]
    discovered_at: datetime
    approved_by: UUID | None
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MCPServerDiscoveryResponse(BaseModel):
    """Summary returned after running protocol tool discovery against an MCP server."""

    server_id: UUID
    workspace_id: UUID
    discovered_count: int
    created_count: int
    updated_count: int
    schema_changed_count: int
    unavailable_count: int
    tools: list[MCPToolResponse]


class MCPToolApprovalRequest(BaseModel):
    """Approval request with optional governance classification overrides."""

    data_category: MCPDataCategory | None = None
    access_mode: MCPToolAccessMode | None = None
    permission_classification: MCPToolPermissionLevel | None = None
    reason: str | None = Field(default=None, max_length=500)


class MCPToolDisableRequest(BaseModel):
    """Disable or reject request for an MCP tool."""

    approval_status: Literal[
        MCPToolApprovalStatus.DISABLED,
        MCPToolApprovalStatus.REJECTED,
    ] = MCPToolApprovalStatus.DISABLED
    reason: str | None = Field(default=None, max_length=500)


class MCPToolPermissionCreateRequest(BaseModel):
    """Explicit permission grant associating an agent/service identity with an MCP tool."""

    agent_identity: str = Field(min_length=2, max_length=120)
    server_id: UUID
    tool_id: UUID
    permission_level: MCPToolPermissionLevel = MCPToolPermissionLevel.READ_ONLY
    is_enabled: bool = True

    @field_validator("agent_identity")
    @classmethod
    def _normalize_agent(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("agent_identity cannot be blank")
        return cleaned


class MCPToolPermissionUpdateRequest(BaseModel):
    """Partial update payload for an MCP tool permission grant."""

    permission_level: MCPToolPermissionLevel | None = None
    is_enabled: bool | None = None


class MCPToolPermissionResponse(BaseModel):
    """MCP tool permission grant response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    agent_identity: str
    server_id: UUID
    tool_id: UUID
    permission_level: MCPToolPermissionLevel
    is_enabled: bool
    granted_by: UUID
    created_at: datetime
    updated_at: datetime


class MCPCredentialCreateRequest(BaseModel):
    """Request to create an encrypted workspace credential for an MCP server."""

    server_id: UUID
    credential_name: str = Field(min_length=1, max_length=80)
    secret_value: str = Field(min_length=1, max_length=4096)
    injection_target: Literal["header", "env", "query"] = "header"
    target_key: str = Field(default="X-API-Key", min_length=1, max_length=80)

    @field_validator("credential_name", "target_key")
    @classmethod
    def _strip_key(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned


class MCPCredentialRotateRequest(BaseModel):
    """Request to rotate an existing encrypted MCP credential."""

    secret_value: str = Field(min_length=1, max_length=4096)


class MCPCredentialResponse(BaseModel):
    """Safe credential metadata response (never returns plaintext or encrypted secrets)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    server_id: UUID
    credential_name: str
    injection_target: str
    target_key: str
    key_version: int
    is_active: bool
    created_by: UUID
    rotated_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
    updated_at: datetime


class MCPExecuteRequest(BaseModel):
    """Gateway request to invoke an approved MCP tool cleanly and securely."""

    server_id: UUID
    tool_id: UUID | None = None
    tool_name: str | None = Field(default=None, min_length=1, max_length=160)
    agent_identity: str = Field(min_length=2, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)
    bypass_cache: bool = False
    correlation_id: str | None = Field(default=None, max_length=64)

    @field_validator("agent_identity")
    @classmethod
    def _normalize_agent(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("agent_identity cannot be blank")
        return cleaned

    @model_validator(mode="after")
    def _require_tool_identifier(self) -> "MCPExecuteRequest":
        if self.tool_id is None and self.tool_name is None:
            raise ValueError("Either tool_id or tool_name must be provided")
        return self


class MCPSourceMetadata(BaseModel):
    """Structured source attribution returned with every MCP gateway response."""

    source_id: UUID | None
    provider_code: str
    original_provider_code: str
    fallback_used: bool
    trust_tier: str
    server_type: str
    server_name: str
    adapter_status: ProviderIntegrationStatus
    attribution: str


class MCPExecutionErrorDetail(BaseModel):
    """Structured error metadata inside standardized execution responses."""

    category: str
    message: str
    retryable: bool = False


class MCPExecuteResponse(BaseModel):
    """Standardized MCP gateway execution response envelope."""

    execution_id: UUID
    server_id: UUID
    tool_id: UUID
    tool_name: str
    provider_code: str
    status: MCPExecutionStatus
    result: Any | None = None
    source_metadata: MCPSourceMetadata
    retrieved_at: datetime
    duration_ms: float
    validation_status: MCPValidationStatus
    cache_status: MCPCacheStatus
    retry_count: int = 0
    untrusted_content_flagged: bool = False
    security_warnings: list[str] = Field(default_factory=list)
    error: MCPExecutionErrorDetail | None = None


class MCPExecutionRecordResponse(BaseModel):
    """Persisted workspace MCP execution telemetry record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    caller_user_id: UUID
    agent_identity: str
    server_id: UUID
    tool_id: UUID
    provider_code: str
    original_provider_code: str
    fallback_used: bool
    execution_status: MCPExecutionStatus
    validation_status: MCPValidationStatus
    cache_status: MCPCacheStatus
    retry_count: int
    duration_ms: float
    error_category: str | None
    error_message: str | None
    request_metadata: dict[str, Any]
    response_metadata: dict[str, Any]
    correlation_id: str | None
    requested_at: datetime
    completed_at: datetime


class MCPProviderCompatibilityEntry(BaseModel):
    """Honest compatibility and verification record for a supported provider adapter."""

    provider_code: str
    display_name: str
    provider_category: str
    trust_tier: TrustTier
    server_type: MCPServerType
    transport_type: MCPTransportType
    status: ProviderIntegrationStatus
    official_mcp_available: bool
    default_endpoint: str | None
    notes: str


class MCPProviderTelemetry(BaseModel):
    """Aggregated telemetry slice for a single provider inside a workspace."""

    provider_code: str
    total_executions: int
    success_count: int
    failure_count: int
    cache_hits: int
    cache_misses: int
    fallback_count: int
    avg_duration_ms: float


class MCPTelemetrySummaryResponse(BaseModel):
    """Workspace-level MCP gateway metrics and provider integration compatibility summary."""

    workspace_id: UUID
    total_executions: int
    success_count: int
    failed_count: int
    timeout_count: int
    rate_limited_count: int
    circuit_open_count: int
    validation_failed_count: int
    unauthorized_count: int
    cache_hits: int
    cache_misses: int
    cache_hit_ratio: float
    fallback_count: int
    avg_duration_ms: float
    p95_duration_ms: float
    providers: list[MCPProviderTelemetry]
    provider_matrix: list[MCPProviderCompatibilityEntry]
