"""Evidence and provenance registry schemas."""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, Field, field_validator

from app.core.reference_data import EvidenceEntityType, EvidenceType, EvidenceValidationStatus


class EvidenceCreateRequest(BaseModel):
    """Create a workspace-scoped provenance evidence record."""

    source_id: UUID
    evidence_type: EvidenceType
    entity_type: EvidenceEntityType
    entity_id: UUID | None = None
    external_id: str | None = Field(default=None, max_length=160)
    title: str | None = Field(default=None, max_length=300)
    source_url: AnyHttpUrl | None = None
    publication_date: date | None = None
    retrieval_timestamp: datetime
    content_hash: str | None = Field(default=None, min_length=16, max_length=128)
    content_reference: str | None = Field(default=None, max_length=512)
    excerpt: str | None = Field(default=None, max_length=4000)
    metadata: dict[str, Any] = Field(default_factory=dict)
    validation_status: EvidenceValidationStatus = EvidenceValidationStatus.RETRIEVED

    @field_validator("retrieval_timestamp")
    @classmethod
    def ensure_utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    @field_validator("validation_status")
    @classmethod
    def disallow_pre_validated_on_create(
        cls, value: EvidenceValidationStatus
    ) -> EvidenceValidationStatus:
        if value == EvidenceValidationStatus.VALIDATED:
            raise ValueError(
                "Evidence cannot be marked 'validated' at creation without verification"
            )
        return value


class EvidenceValidateRequest(BaseModel):
    """Verify and promote an evidence record to validated status."""

    expected_content_hash: str = Field(min_length=16, max_length=128)
    validation_notes: str | None = Field(default=None, max_length=1000)


class EvidenceResponse(BaseModel):
    """Serialized evidence record."""

    id: UUID
    workspace_id: UUID
    source_id: UUID
    evidence_type: EvidenceType
    entity_type: EvidenceEntityType
    entity_id: UUID | None
    external_id: str | None
    title: str | None
    source_url: str | None
    publication_date: date | None
    retrieval_timestamp: datetime
    content_hash: str | None
    content_reference: str | None
    excerpt: str | None
    metadata: dict[str, Any]
    validation_status: EvidenceValidationStatus
    created_at: datetime
