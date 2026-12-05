"""Data ingestion metadata request and response schemas."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.reference_data import IngestionDataType, IngestionStatus


class IngestionRecordCreateRequest(BaseModel):
    """Create an ingestion metadata execution record (metadata only)."""

    source_id: UUID
    data_type: IngestionDataType
    status: IngestionStatus = IngestionStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    records_processed: int = Field(default=0, ge=0)
    records_failed: int = Field(default=0, ge=0)
    error_summary: str | None = Field(default=None, max_length=4000)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("started_at", "completed_at")
    @classmethod
    def normalize_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_timestamps(self) -> "IngestionRecordCreateRequest":
        if (
            self.started_at is not None
            and self.completed_at is not None
            and self.completed_at < self.started_at
        ):
            raise ValueError("completed_at must not precede started_at")
        return self


class IngestionRecordResponse(BaseModel):
    """Serialized ingestion metadata record."""

    id: UUID
    workspace_id: UUID
    source_id: UUID
    data_type: IngestionDataType
    status: IngestionStatus
    started_at: datetime
    completed_at: datetime | None
    records_processed: int
    records_failed: int
    error_summary: str | None
    metadata: dict[str, Any]
    created_by: UUID
    created_at: datetime
