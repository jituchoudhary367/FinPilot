"""Workspace-scoped MCP tool registry ORM model."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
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


class MCPTool(Base):
    """Discovered and governed MCP tool entry inside a workspace."""

    __tablename__ = "mcp_tools"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_mcp_tools_ws_id"),
        UniqueConstraint("workspace_id", "server_id", "tool_name", name="uq_mcp_tools_ws_srv_name"),
        ForeignKeyConstraint(
            ["workspace_id", "server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_tools_ws_server",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "data_category IN ("
            "'filings', 'financials', 'market_data', 'economic', 'news', 'reference', 'other'"
            ")",
            name="valid_data_category",
        ),
        CheckConstraint("access_mode IN ('read', 'write')", name="valid_access_mode"),
        CheckConstraint(
            "approval_status IN ("
            "'discovered', 'pending_approval', 'approved', "
            "'disabled', 'rejected', 'schema_changed'"
            ")",
            name="valid_approval_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    server_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    tool_name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    provider_code: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_schema: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    output_schema: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    permission_classification: Mapped[str] = mapped_column(
        String(40), nullable=False, default="read_only", server_default=text("'read_only'")
    )
    data_category: Mapped[str] = mapped_column(
        String(32), nullable=False, default="other", server_default=text("'other'")
    )
    access_mode: Mapped[str] = mapped_column(
        String(16), nullable=False, default="read", server_default=text("'read'")
    )
    approval_status: Mapped[str] = mapped_column(
        String(24),
        index=True,
        nullable=False,
        default="discovered",
        server_default=text("'discovered'"),
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_available: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    schema_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    discovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
    approved_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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
