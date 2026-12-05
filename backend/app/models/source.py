"""Global source registry ORM model."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Source(Base):
    """Global financial data provider registry entry.

    Sources represent global provider definitions (e.g., SEC EDGAR, FRED, Alpha Vantage)
    distinct from workspace-owned financial observations and future workspace credentials.
    """

    __tablename__ = "sources"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('official_regulator', 'central_bank', 'exchange', "
            "'multilateral_institution', 'market_data_provider', 'financial_news', "
            "'research_provider', 'company_disclosure', 'community_adapter')",
            name="valid_source_type",
        ),
        CheckConstraint("trust_tier IN ('tier_1', 'tier_2', 'tier_3')", name="valid_trust_tier"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    provider_code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    trust_tier: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    jurisdiction: Mapped[str | None] = mapped_column(String(64), nullable=True)
    documentation_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    licensing_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    redistribution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_official_provider: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_by: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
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
