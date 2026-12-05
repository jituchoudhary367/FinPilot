"""Portfolio and holding request and response schemas."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class PortfolioCreateRequest(BaseModel):
    """Create a workspace-owned portfolio."""

    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    base_currency: str = Field(min_length=3, max_length=10)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Portfolio name must be at least 2 characters")
        return cleaned

    @field_validator("base_currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class PortfolioResponse(BaseModel):
    """Serialized workspace portfolio."""

    id: UUID
    workspace_id: UUID
    name: str
    description: str | None
    base_currency: str
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class PortfolioHoldingCreateRequest(BaseModel):
    """Create a position inside a workspace portfolio."""

    security_id: UUID
    quantity: Decimal = Field(gt=0, max_digits=24, decimal_places=8)
    average_purchase_price: Decimal | None = Field(
        default=None, ge=0, max_digits=20, decimal_places=6
    )
    currency: str = Field(min_length=3, max_length=10)
    acquisition_date: date | None = None

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class PortfolioHoldingResponse(BaseModel):
    """Serialized workspace portfolio holding."""

    id: UUID
    workspace_id: UUID
    portfolio_id: UUID
    security_id: UUID
    quantity: Decimal
    average_purchase_price: Decimal | None
    currency: str
    acquisition_date: date | None
    created_at: datetime
    updated_at: datetime
