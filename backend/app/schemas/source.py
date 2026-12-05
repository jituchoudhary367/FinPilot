"""Source registry request and response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, Field, field_validator

from app.core.reference_data import SourceType, TrustTier


class SourceCreateRequest(BaseModel):
    """Register a new data provider in the global source registry."""

    name: str = Field(min_length=2, max_length=150)
    provider_code: str = Field(min_length=2, max_length=64, pattern=r"^[A-Z0-9_]+$")
    description: str = Field(min_length=4, max_length=2000)
    source_type: SourceType
    base_url: AnyHttpUrl | None = None
    trust_tier: TrustTier
    jurisdiction: str | None = Field(default=None, max_length=64)
    documentation_url: AnyHttpUrl | None = None
    licensing_notes: str | None = Field(default=None, max_length=2000)
    redistribution_notes: str | None = Field(default=None, max_length=2000)
    is_official_provider: bool = False

    @field_validator("provider_code", mode="before")
    @classmethod
    def normalize_provider_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("name", "description")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be blank")
        return cleaned


class SourceUpdateRequest(BaseModel):
    """Update mutable source registry attributes."""

    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, min_length=4, max_length=2000)
    source_type: SourceType | None = None
    base_url: AnyHttpUrl | None = None
    trust_tier: TrustTier | None = None
    jurisdiction: str | None = Field(default=None, max_length=64)
    documentation_url: AnyHttpUrl | None = None
    licensing_notes: str | None = Field(default=None, max_length=2000)
    redistribution_notes: str | None = Field(default=None, max_length=2000)
    is_official_provider: bool | None = None
    is_active: bool | None = None


class SourceResponse(BaseModel):
    """Serialized global data source definition."""

    id: UUID
    name: str
    provider_code: str
    description: str
    source_type: SourceType
    base_url: str | None
    trust_tier: TrustTier
    jurisdiction: str | None
    documentation_url: str | None
    licensing_notes: str | None
    redistribution_notes: str | None
    is_official_provider: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
