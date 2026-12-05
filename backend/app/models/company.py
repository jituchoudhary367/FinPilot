"""Workspace-scoped company entity ORM model."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Company(Base):
    """Company researched within a specific FinPilot workspace."""

    __tablename__ = "companies"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_companies_ws_id"),
        UniqueConstraint("workspace_id", "name", "country", name="uq_companies_ws_name_country"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    workspace_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    legal_name: Mapped[str | None] = mapped_column(String(240), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sector: Mapped[str] = mapped_column(
        String(48), ForeignKey("ref_sectors.code", ondelete="RESTRICT"), index=True, nullable=False
    )
    industry: Mapped[str] = mapped_column(
        String(48),
        ForeignKey("ref_industries.code", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    country: Mapped[str] = mapped_column(
        String(16),
        ForeignKey("ref_countries.code", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    exchange: Mapped[str] = mapped_column(
        String(24), ForeignKey("ref_exchanges.code", ondelete="RESTRICT"), nullable=False
    )
    currency: Mapped[str] = mapped_column(
        String(10), ForeignKey("ref_currencies.code", ondelete="RESTRICT"), nullable=False
    )
    website: Mapped[str | None] = mapped_column(String(512), nullable=True)
    identifiers: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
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
