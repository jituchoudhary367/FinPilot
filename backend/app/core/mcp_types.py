"""Controlled enums and classifications for the Centralized MCP Gateway."""

from enum import StrEnum


class MCPServerType(StrEnum):
    """Origin classification of an MCP server."""

    OFFICIAL = "official"
    COMMUNITY_ADAPTER = "community_adapter"
    INTERNAL_ADAPTER = "internal_adapter"


class MCPTransportType(StrEnum):
    """Supported MCP protocol transports."""

    STDIO = "stdio"
    STREAMABLE_HTTP = "streamable_http"


class MCPServerStatus(StrEnum):
    """Lifecycle states of a registered MCP server."""

    REGISTERED = "registered"
    ENABLED = "enabled"
    DISABLED = "disabled"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    DEGRADED = "degraded"
    ERROR = "error"


class MCPToolApprovalStatus(StrEnum):
    """Approval lifecycle states for discovered MCP tools."""

    DISCOVERED = "discovered"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    DISABLED = "disabled"
    REJECTED = "rejected"
    SCHEMA_CHANGED = "schema_changed"


class MCPToolAccessMode(StrEnum):
    """Operational safety classification of an MCP tool."""

    READ = "read"
    WRITE = "write"


class MCPToolPermissionLevel(StrEnum):
    """Caller permission levels granted for an approved MCP tool."""

    READ_ONLY = "read_only"
    EXECUTE = "execute"


class MCPDataCategory(StrEnum):
    """Financial domain classification for MCP tools."""

    FILINGS = "filings"
    FINANCIALS = "financials"
    MARKET_DATA = "market_data"
    ECONOMIC = "economic"
    NEWS = "news"
    REFERENCE = "reference"
    OTHER = "other"


class MCPCircuitState(StrEnum):
    """Circuit-breaker state for an MCP server."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class MCPExecutionStatus(StrEnum):
    """Outcome statuses for MCP gateway execution attempts."""

    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    CIRCUIT_OPEN = "circuit_open"
    VALIDATION_FAILED = "validation_failed"
    UNAUTHORIZED = "unauthorized"


class MCPValidationStatus(StrEnum):
    """Schema validation result status for MCP tool responses."""

    VALID = "valid"
    INVALID = "invalid"
    UNVALIDATED = "unvalidated"


class MCPCacheStatus(StrEnum):
    """Cache lookup outcome for an MCP execution."""

    HIT = "hit"
    MISS = "miss"
    BYPASS = "bypass"


class ProviderIntegrationStatus(StrEnum):
    """Actual verification status of a financial data provider adapter."""

    VERIFIED = "VERIFIED"
    IMPLEMENTED = "IMPLEMENTED"
    TESTED = "TESTED"
    PENDING = "PENDING"
    UNSUPPORTED = "UNSUPPORTED"
