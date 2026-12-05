"""Mutable execution context shared across Phase 5 pipeline stages."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from app.core.processing_types import ProcessingDomain
from app.models.data_processing_run import DataProcessingRun
from app.models.raw_data_record import RawDataRecord
from app.schemas.mcp import MCPExecuteResponse
from app.schemas.processing import (
    ExchangeRateSpec,
    ExtractionBatchResult,
    NormalizedFinancialObservation,
    ValidationReport,
)


@dataclass
class ValidatedObservationPackage:
    """Pairs a normalized observation with its layered validation report."""

    index: int
    observation: NormalizedFinancialObservation
    report: ValidationReport
    persisted_entity_type: str | None = None
    persisted_entity_id: UUID | None = None
    evidence_id: UUID | None = None
    validation_result_id: UUID | None = None
    reconciliation_id: UUID | None = None


@dataclass
class PipelineContext:
    """In-memory stage state cleanly serialized into DataProcessingStage telemetry."""

    workspace_id: UUID
    actor_user_id: UUID
    run: DataProcessingRun
    domain: ProcessingDomain
    source_id: UUID
    company_id: UUID | None = None
    security_id: UUID | None = None
    target_currency: str | None = None
    exchange_rate: ExchangeRateSpec | None = None
    gateway_response: MCPExecuteResponse | None = None
    raw_record: RawDataRecord | None = None
    retrieval_timestamp: datetime | None = None
    extraction_batch: ExtractionBatchResult | None = None
    normalized_observations: list[NormalizedFinancialObservation] = field(default_factory=list)
    validated_packages: list[ValidatedObservationPackage] = field(default_factory=list)
    stage_outputs: dict[str, dict[str, Any]] = field(default_factory=dict)
    has_partial_failures: bool = False
    requires_review: bool = False
