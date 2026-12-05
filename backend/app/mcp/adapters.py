"""Financial provider adapter registry and honest compatibility matrix."""

from dataclasses import dataclass
from typing import Any

from app.core.mcp_types import (
    MCPServerType,
    MCPTransportType,
    ProviderIntegrationStatus,
)
from app.core.reference_data import SourceType, TrustTier
from app.schemas.mcp import MCPProviderCompatibilityEntry


@dataclass(frozen=True)
class ProviderAdapterProfile:
    """Adapter behavior, compliance constraints, and metadata for a financial provider."""

    provider_code: str
    display_name: str
    provider_category: str
    trust_tier: TrustTier
    server_type: MCPServerType
    transport_type: MCPTransportType
    status: ProviderIntegrationStatus
    official_mcp_available: bool
    default_endpoint: str | None
    recommended_rate_limit_per_minute: int
    default_headers: dict[str, str]
    notes: str

    def normalize_result(self, tool_name: str, payload: Any) -> Any:
        """Normalize provider response envelopes cleanly without dropping original shape."""
        if isinstance(payload, dict):
            return {
                "provider_code": self.provider_code,
                "tool_name": tool_name,
                **payload,
            }
        return payload

    def to_compatibility_entry(self) -> MCPProviderCompatibilityEntry:
        """Convert adapter metadata into an API-facing compatibility matrix row."""
        return MCPProviderCompatibilityEntry(
            provider_code=self.provider_code,
            display_name=self.display_name,
            provider_category=self.provider_category,
            trust_tier=self.trust_tier,
            server_type=self.server_type,
            transport_type=self.transport_type,
            status=self.status,
            official_mcp_available=self.official_mcp_available,
            default_endpoint=self.default_endpoint,
            notes=self.notes,
        )


_PROVIDER_PROFILES: dict[str, ProviderAdapterProfile] = {
    "ALPHA_VANTAGE": ProviderAdapterProfile(
        provider_code="ALPHA_VANTAGE",
        display_name="Alpha Vantage",
        provider_category=SourceType.MARKET_DATA_PROVIDER.value,
        trust_tier=TrustTier.TIER_2,
        server_type=MCPServerType.OFFICIAL,
        transport_type=MCPTransportType.STREAMABLE_HTTP,
        status=ProviderIntegrationStatus.IMPLEMENTED,
        official_mcp_available=True,
        default_endpoint="https://mcp.alphavantage.co/mcp",
        recommended_rate_limit_per_minute=25,
        default_headers={"Accept": "application/json, text/event-stream"},
        notes=(
            "Official Alpha Vantage remote Streamable HTTP MCP endpoint supported via adapter "
            "and encrypted workspace API key credential; live remote calls require workspace key."
        ),
    ),
    "SEC_EDGAR": ProviderAdapterProfile(
        provider_code="SEC_EDGAR",
        display_name="SEC EDGAR",
        provider_category=SourceType.OFFICIAL_REGULATOR.value,
        trust_tier=TrustTier.TIER_1,
        server_type=MCPServerType.COMMUNITY_ADAPTER,
        transport_type=MCPTransportType.STDIO,
        status=ProviderIntegrationStatus.IMPLEMENTED,
        official_mcp_available=False,
        default_endpoint="https://data.sec.gov",
        recommended_rate_limit_per_minute=300,
        default_headers={"User-Agent": "FinPilotResearchPlatform/1.0 (compliance@finpilot.local)"},
        notes=(
            "Official SEC EDGAR REST APIs exist with mandatory User-Agent declaration and "
            "10 req/s ceiling; no official SEC MCP server exists, so wrapped via adapter."
        ),
    ),
    "FRED": ProviderAdapterProfile(
        provider_code="FRED",
        display_name="Federal Reserve Economic Data (FRED)",
        provider_category=SourceType.CENTRAL_BANK.value,
        trust_tier=TrustTier.TIER_1,
        server_type=MCPServerType.COMMUNITY_ADAPTER,
        transport_type=MCPTransportType.STDIO,
        status=ProviderIntegrationStatus.IMPLEMENTED,
        official_mcp_available=False,
        default_endpoint="https://api.stlouisfed.org/fred",
        recommended_rate_limit_per_minute=120,
        default_headers={"Accept": "application/json"},
        notes=(
            "Official St. Louis Fed FRED REST API exists (requires API key); no official FRED MCP "
            "server exists, so exposed through controlled internal/community adapter."
        ),
    ),
    "WORLD_BANK": ProviderAdapterProfile(
        provider_code="WORLD_BANK",
        display_name="World Bank Open Data",
        provider_category=SourceType.MULTILATERAL_INSTITUTION.value,
        trust_tier=TrustTier.TIER_1,
        server_type=MCPServerType.INTERNAL_ADAPTER,
        transport_type=MCPTransportType.STDIO,
        status=ProviderIntegrationStatus.IMPLEMENTED,
        official_mcp_available=False,
        default_endpoint="https://api.worldbank.org/v2",
        recommended_rate_limit_per_minute=120,
        default_headers={"Accept": "application/json"},
        notes=(
            "Official World Bank v2 REST API is public; no official World Bank MCP server exists."
        ),
    ),
    "IMF": ProviderAdapterProfile(
        provider_code="IMF",
        display_name="International Monetary Fund (IMF) Data",
        provider_category=SourceType.MULTILATERAL_INSTITUTION.value,
        trust_tier=TrustTier.TIER_1,
        server_type=MCPServerType.INTERNAL_ADAPTER,
        transport_type=MCPTransportType.STDIO,
        status=ProviderIntegrationStatus.IMPLEMENTED,
        official_mcp_available=False,
        default_endpoint="https://www.imf.org/external/datamapper/api/v1",
        recommended_rate_limit_per_minute=60,
        default_headers={"Accept": "application/json"},
        notes=("Official IMF DataMapper / SDMX APIs exist; no official IMF MCP server exists."),
    ),
    "RBI": ProviderAdapterProfile(
        provider_code="RBI",
        display_name="Reserve Bank of India (RBI)",
        provider_category=SourceType.CENTRAL_BANK.value,
        trust_tier=TrustTier.TIER_1,
        server_type=MCPServerType.INTERNAL_ADAPTER,
        transport_type=MCPTransportType.STDIO,
        status=ProviderIntegrationStatus.PENDING,
        official_mcp_available=False,
        default_endpoint="https://data.rbi.org.in",
        recommended_rate_limit_per_minute=30,
        default_headers={"Accept": "application/json"},
        notes=(
            "No official RBI MCP server or universal open developer MCP contract; registered in "
            "adapter matrix as PENDING pending standardized DBIE publication adapter."
        ),
    ),
    "NSE": ProviderAdapterProfile(
        provider_code="NSE",
        display_name="National Stock Exchange of India (NSE)",
        provider_category=SourceType.EXCHANGE.value,
        trust_tier=TrustTier.TIER_1,
        server_type=MCPServerType.INTERNAL_ADAPTER,
        transport_type=MCPTransportType.STREAMABLE_HTTP,
        status=ProviderIntegrationStatus.UNSUPPORTED,
        official_mcp_available=False,
        default_endpoint=None,
        recommended_rate_limit_per_minute=30,
        default_headers={},
        notes=(
            "No official public MCP server; real-time/historical redistribution requires "
            "commercial exchange licensing."
        ),
    ),
    "BSE": ProviderAdapterProfile(
        provider_code="BSE",
        display_name="BSE India",
        provider_category=SourceType.EXCHANGE.value,
        trust_tier=TrustTier.TIER_1,
        server_type=MCPServerType.INTERNAL_ADAPTER,
        transport_type=MCPTransportType.STREAMABLE_HTTP,
        status=ProviderIntegrationStatus.UNSUPPORTED,
        official_mcp_available=False,
        default_endpoint=None,
        recommended_rate_limit_per_minute=30,
        default_headers={},
        notes=(
            "No official public MCP server; automated market feed access requires institutional "
            "data agreement."
        ),
    ),
}

_DEFAULT_PROFILE = ProviderAdapterProfile(
    provider_code="CUSTOM",
    display_name="Custom / Workspace Adapter",
    provider_category=SourceType.COMMUNITY_ADAPTER.value,
    trust_tier=TrustTier.TIER_3,
    server_type=MCPServerType.INTERNAL_ADAPTER,
    transport_type=MCPTransportType.STDIO,
    status=ProviderIntegrationStatus.IMPLEMENTED,
    official_mcp_available=False,
    default_endpoint=None,
    recommended_rate_limit_per_minute=60,
    default_headers={},
    notes="Custom or test MCP server registered explicitly by workspace administrators.",
)


def get_provider_adapter(provider_code: str) -> ProviderAdapterProfile:
    """Resolve the provider adapter profile for a normalized provider code."""
    normalized = provider_code.strip().upper()
    return _PROVIDER_PROFILES.get(normalized, _DEFAULT_PROFILE)


def list_provider_compatibility() -> list[MCPProviderCompatibilityEntry]:
    """Return the truthful provider integration compatibility matrix."""
    return [profile.to_compatibility_entry() for profile in _PROVIDER_PROFILES.values()]
