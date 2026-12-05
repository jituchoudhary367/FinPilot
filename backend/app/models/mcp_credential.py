"""Encrypted-at-rest workspace MCP provider credential ORM model."""

from datetime import UTC, datetime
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
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MCPCredential(Base):
    """Encrypted provider credential bound to a workspace MCP server."""

    __tablename__ = "mcp_credentials"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "server_id",
            "credential_name",
            name="uq_mcp_credentials_ws_srv_name",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "server_id"],
            ["mcp_servers.workspace_id", "mcp_servers.id"],
            name="fk_mcp_credentials_ws_server",
            ondelete="CASCADE",
        ),
        CheckConstraint("key_version >= 1", name="positive_key_version"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    server_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    credential_name: Mapped[str] = mapped_column(String(80), nullable=False)
    encrypted_secret: Mapped[str] = mapped_column(Text, nullable=False)
    injection_target: Mapped[str] = mapped_column(
        String(32), nullable=False, default="header", server_default=text("'header'")
    )
    target_key: Mapped[str] = mapped_column(
        String(80), nullable=False, default="X-API-Key", server_default=text("'X-API-Key'")
    )
    key_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_by: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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
