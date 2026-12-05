"""Company request and response schemas."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, Field, field_validator


class CompanyCreateRequest(BaseModel):
    """Create a company researched inside the active workspace."""

    name: str = Field(min_length=1, max_length=160)
    legal_name: str | None = Field(default=None, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    sector: str = Field(min_length=2, max_length=48)
    industry: str = Field(min_length=2, max_length=48)
    country: str = Field(min_length=2, max_length=16)
    exchange: str = Field(min_length=2, max_length=24)
    currency: str = Field(min_length=3, max_length=10)
    website: AnyHttpUrl | None = None
    identifiers: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Company name must not be blank")
        return cleaned

    @field_validator("sector", "industry", "country", "exchange", "currency", mode="before")
    @classmethod
    def normalize_ref_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class CompanyUpdateRequest(BaseModel):
    """Update mutable company fields inside the active workspace."""

    name: str | None = Field(default=None, min_length=1, max_length=160)
    legal_name: str | None = Field(default=None, max_length=240)
    description: str | None = Field(default=None, max_length=4000)
    sector: str | None = Field(default=None, min_length=2, max_length=48)
    industry: str | None = Field(default=None, min_length=2, max_length=48)
    country: str | None = Field(default=None, min_length=2, max_length=16)
    exchange: str | None = Field(default=None, min_length=2, max_length=24)
    currency: str | None = Field(default=None, min_length=3, max_length=10)
    website: AnyHttpUrl | None = None
    identifiers: dict[str, Any] | None = None

    @field_validator("sector", "industry", "country", "exchange", "currency", mode="before")
    @classmethod
    def normalize_ref_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class CompanyResponse(BaseModel):
    """Serialized workspace company record."""

    id: UUID
    workspace_id: UUID
    name: str
    legal_name: str | None
    description: str | None
    sector: str
    industry: str
    country: str
    exchange: str
    currency: str
    website: str | None
    identifiers: dict[str, Any]
    created_at: datetime
    updated_at: datetime
