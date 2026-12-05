"""Security request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.core.reference_data import SecurityStatus, SecurityType


class SecurityCreateRequest(BaseModel):
    """Create a tradable security associated with a company in the active workspace."""

    company_id: UUID
    ticker: str = Field(min_length=1, max_length=32)
    exchange: str = Field(min_length=2, max_length=24)
    isin: str | None = Field(default=None, pattern=r"^[A-Z0-9]{12}$")
    currency: str = Field(min_length=3, max_length=10)
    security_type: SecurityType = SecurityType.EQUITY
    status: SecurityStatus = SecurityStatus.ACTIVE

    @field_validator("ticker", "exchange", "currency", "isin", mode="before")
    @classmethod
    def normalize_upper(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            return cleaned or None
        return value


class SecurityResponse(BaseModel):
    """Serialized workspace security record."""

    id: UUID
    workspace_id: UUID
    company_id: UUID
    ticker: str
    exchange: str
    isin: str | None
    currency: str
    security_type: SecurityType
    status: SecurityStatus
    created_at: datetime
    updated_at: datetime
