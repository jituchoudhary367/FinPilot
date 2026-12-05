"""Workspace-scoped MCP execution log ORM model."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MCPExecution(Base):
    """Persistent execution telemetry and provenance record for MCP gateway calls."""

    __tablename__ = "mcp_executions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_executions_ws_server",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "tool_id"],
            ["mcp_tools.workspace_id", "mcp_tools.id"],
            name="fk_mcp_executions_ws_tool",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "execution_status IN ('success', 'failed', 'timeout', 'rate_limited', "
            "'circuit_open', 'validation_failed', 'unauthorized')",
            name="valid_execution_status",
        ),
        CheckConstraint(
            "validation_status IN ('valid', 'invalid', 'unvalidated')",
            name="valid_validation_status",
        ),
        CheckConstraint(
            "cache_status IN ('hit', 'miss', 'bypass')",
            name="valid_cache_status",
        ),
        CheckConstraint("retry_count >= 0", name="non_negative_retry_count"),
        CheckConstraint("duration_ms >= 0", name="non_negative_duration"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    caller_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    agent_identity: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    server_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    tool_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    provider_code: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    original_provider_code: Mapped[str] = mapped_column(String(64), nullable=False)
    fallback_used: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    execution_status: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(24), nullable=False)
    cache_status: Mapped[str] = mapped_column(String(16), nullable=False)
    retry_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    request_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    response_metadata: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    correlation_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
        index=True,
    )
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(tz=UTC),
        server_default=func.now(),
    )
