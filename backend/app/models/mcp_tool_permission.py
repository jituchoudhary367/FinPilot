"""Workspace-scoped agent/service MCP tool permission ORM model."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MCPToolPermission(Base):
    """Explicit authorization grant binding an agent/service identity to an MCP tool."""

    __tablename__ = "mcp_tool_permissions"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "agent_identity",
            "tool_id",
            name="uq_mcp_tool_permissions_ws_agent_tool",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_tool_permissions_ws_server",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "tool_id"],
            ["mcp_tools.workspace_id", "mcp_tools.id"],
            name="fk_mcp_tool_permissions_ws_tool",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "permission_level IN ('read_only', 'execute')",
            name="valid_permission_level",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    agent_identity: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    server_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    tool_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    permission_level: Mapped[str] = mapped_column(
        String(24), nullable=False, default="read_only", server_default=text("'read_only'")
    )
    is_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    granted_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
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
