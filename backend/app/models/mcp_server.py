"""Workspace-scoped MCP server registry ORM model."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MCPServer(Base):
    """Approved MCP server definition scoped to a workspace."""

    __tablename__ = "mcp_servers"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_mcp_servers_ws_id"),
        UniqueConstraint("workspace_id", "name", name="uq_mcp_servers_ws_name"),
        ForeignKeyConstraint(
            ["workspace_id", "fallback_server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_servers_ws_fallback",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "server_type IN ('official', 'community_adapter', 'internal_adapter')",
            name="valid_server_type",
        ),
        CheckConstraint(
            "transport_type IN ('stdio', 'streamable_http')",
            name="valid_transport_type",
        ),
        CheckConstraint(
            "trust_tier IN ('tier_1', 'tier_2', 'tier_3')",
            name="valid_trust_tier",
        ),
        CheckConstraint(
            "status IN ('registered', 'enabled', 'disabled', "
            "'connecting', 'connected', 'degraded', 'error')",
            name="valid_status",
        ),
        CheckConstraint(
            "circuit_state IN ('closed', 'open', 'half_open')",
            name="valid_circuit_state",
        ),
        CheckConstraint("rate_limit_per_minute >= 1", name="positive_rate_limit"),
        CheckConstraint("cache_ttl_seconds >= 0", name="non_negative_cache_ttl"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider_code: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    server_type: Mapped[str] = mapped_column(String(32), nullable=False)
    transport_type: Mapped[str] = mapped_column(String(32), nullable=False)
    connection_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    provider_category: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="RESTRICT"),
        index=True,
        nullable=True,
    )
    trust_tier: Mapped[str] = mapped_column(String(20), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    status: Mapped[str] = mapped_column(
        String(24),
        index=True,
        nullable=False,
        default="registered",
        server_default=text("'registered'"),
    )
    health_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unknown", server_default=text("'unknown'")
    )
    circuit_state: Mapped[str] = mapped_column(
        String(20), nullable=False, default="closed", server_default=text("'closed'")
    )
    failure_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    circuit_opened_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    rate_limit_per_minute: Mapped[int] = mapped_column(
        Integer, nullable=False, default=60, server_default=text("60")
    )
    cache_ttl_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=300, server_default=text("300")
    )
    fallback_server_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        onupdate=func.now(),
    )
