"""Financial statement request and response schemas."""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.reference_data import ReportingPeriodType, StatementType


class FinancialStatementCreateRequest(BaseModel):
    """Create a normalized workspace-scoped financial statement header."""

    company_id: UUID
    statement_type: StatementType
    reporting_period_type: ReportingPeriodType
    fiscal_year: int = Field(ge=1900, le=2100)
    period_start: date
    period_end: date
    publication_date: date
    filing_date: date | None = None
    currency: str = Field(min_length=3, max_length=10)
    reporting_standard: str | None = Field(default=None, max_length=40)
    methodology_notes: str | None = Field(default=None, max_length=2000)
    source_id: UUID
    evidence_id: UUID | None = None

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @model_validator(mode="after")
    def validate_period_and_ttm_rules(self) -> "FinancialStatementCreateRequest":
        if self.period_start > self.period_end:
            raise ValueError("period_start must not be after period_end")
        if self.reporting_period_type == ReportingPeriodType.TTM and (
            self.methodology_notes is None or not self.methodology_notes.strip()
        ):
            raise ValueError("methodology_notes is required when reporting_period_type is 'ttm'")
        return self


class FinancialStatementResponse(BaseModel):
    """Serialized financial statement record."""

    id: UUID
    workspace_id: UUID
    company_id: UUID
    statement_type: StatementType
    reporting_period_type: ReportingPeriodType
    fiscal_year: int
    period_start: date
    period_end: date
    publication_date: date
    filing_date: date | None
    currency: str
    reporting_standard: str | None
    methodology_notes: str | None
    source_id: UUID
    evidence_id: UUID | None
    created_at: datetime
    updated_at: datetime
