"""Financial metric observation request and response schemas."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.reference_data import MetricType, MetricUnit, ReportingPeriodType


class FinancialMetricCreateRequest(BaseModel):
    """Create a workspace-scoped financial metric observation with exact decimal precision."""

    company_id: UUID
    statement_id: UUID | None = None
    metric_code: str = Field(min_length=2, max_length=80, pattern=r"^[A-Za-z0-9_.-]+$")
    metric_name: str = Field(min_length=2, max_length=160)
    metric_type: MetricType
    value: Decimal = Field(max_digits=24, decimal_places=6)
    original_value: Decimal | None = Field(default=None, max_digits=24, decimal_places=6)
    unit: MetricUnit
    currency: str | None = Field(default=None, min_length=3, max_length=10)
    period_start: date
    period_end: date
    reporting_period_type: ReportingPeriodType
    source_id: UUID
    evidence_id: UUID | None = None

    @field_validator("metric_code", mode="before")
    @classmethod
    def normalize_metric_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip().upper()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def validate_unit_currency_and_period(self) -> "FinancialMetricCreateRequest":
        if self.period_start > self.period_end:
            raise ValueError("period_start must not be after period_end")
        if self.unit == MetricUnit.CURRENCY and not self.currency:
            raise ValueError("currency is required when unit is 'currency'")
        return self


class FinancialMetricResponse(BaseModel):
    """Serialized financial metric observation."""

    id: UUID
    workspace_id: UUID
    company_id: UUID
    statement_id: UUID | None
    metric_code: str
    metric_name: str
    metric_type: MetricType
    value: Decimal
    original_value: Decimal | None
    unit: MetricUnit
    currency: str | None
    period_start: date
    period_end: date
    reporting_period_type: ReportingPeriodType
    source_id: UUID
    evidence_id: UUID | None
    created_at: datetime
