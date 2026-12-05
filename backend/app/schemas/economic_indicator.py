"""Economic indicator observation request and response schemas."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.reference_data import EconomicFrequency, GeographicScope, MetricUnit


class EconomicIndicatorCreateRequest(BaseModel):
    """Create a workspace-scoped macroeconomic observation preserving revisions."""

    indicator_code: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_.-]+$")
    indicator_name: str = Field(min_length=2, max_length=180)
    country_code: str | None = Field(default=None, min_length=2, max_length=16)
    geographic_scope: GeographicScope
    observation_period: str = Field(min_length=2, max_length=32)
    period_start: date | None = None
    period_end: date | None = None
    value: Decimal = Field(max_digits=24, decimal_places=6)
    unit: MetricUnit
    currency: str | None = Field(default=None, min_length=3, max_length=10)
    frequency: EconomicFrequency
    publication_date: date | None = None
    revision_number: int = Field(default=1, ge=1)
    source_id: UUID
    evidence_id: UUID | None = None

    @field_validator("indicator_code", "country_code", "currency", mode="before")
    @classmethod
    def normalize_upper(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def validate_scope_period_and_currency(self) -> "EconomicIndicatorCreateRequest":
        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_start > self.period_end
        ):
            raise ValueError("period_start must not be after period_end")
        if self.unit == MetricUnit.CURRENCY and not self.currency:
            raise ValueError("currency is required when unit is 'currency'")
        if self.geographic_scope == GeographicScope.COUNTRY and not self.country_code:
            raise ValueError("country_code is required when geographic_scope is 'country'")
        return self


class EconomicIndicatorResponse(BaseModel):
    """Serialized economic indicator observation."""

    id: UUID
    workspace_id: UUID
    indicator_code: str
    indicator_name: str
    country_code: str | None
    geographic_scope: GeographicScope
    observation_period: str
    period_start: date | None
    period_end: date | None
    value: Decimal
    unit: MetricUnit
    currency: str | None
    frequency: EconomicFrequency
    publication_date: date | None
    revision_number: int
    source_id: UUID
    evidence_id: UUID | None
    created_at: datetime
