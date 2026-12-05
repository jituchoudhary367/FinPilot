"""Global reference lookup ORM models (currencies, countries, exchanges, sectors, industries)."""

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReferenceCurrency(Base):
    """Canonical ISO 4217 currency reference table."""

    __tablename__ = "ref_currencies"

    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)


class ReferenceCountry(Base):
    """Canonical country / geographic code reference table."""

    __tablename__ = "ref_countries"

    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)


class ReferenceExchange(Base):
    """Canonical securities exchange reference table."""

    __tablename__ = "ref_exchanges"

    code: Mapped[str] = mapped_column(String(24), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    country_code: Mapped[str] = mapped_column(
        String(16), ForeignKey("ref_countries.code", ondelete="RESTRICT"), nullable=False
    )


class ReferenceSector(Base):
    """Canonical equity/industry sector reference table."""

    __tablename__ = "ref_sectors"

    code: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)


class ReferenceIndustry(Base):
    """Canonical industry classification linked to a sector."""

    __tablename__ = "ref_industries"

    code: Mapped[str] = mapped_column(String(48), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sector_code: Mapped[str] = mapped_column(
        String(48), ForeignKey("ref_sectors.code", ondelete="RESTRICT"), nullable=False
    )
