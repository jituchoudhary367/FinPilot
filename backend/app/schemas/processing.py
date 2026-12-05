"""Pydantic schemas and intermediate typed contracts for Phase 5 processing engine."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.processing_types import (
    CalculationStatus,
    MappingClassificationStatus,
    ProcessingDomain,
    ProcessingStageStatus,
    ProcessingStatus,
    ReconciliationConflictStatus,
    ValidationOutcomeStatus,
)
from app.core.reference_data import ReportingPeriodType, StatementType


class ExchangeRateSpec(BaseModel):
    """Explicit historical FX conversion specification required for currency normalization."""

    from_currency: str = Field(min_length=3, max_length=10)
    to_currency: str = Field(min_length=3, max_length=10)
    rate: Decimal = Field(gt=0)
    observation_date: date
    source: str = Field(min_length=2, max_length=120)
    methodology: str = Field(min_length=2, max_length=80)


class ProcessingRunCreateRequest(BaseModel):
    """Trigger a workspace-scoped financial data processing pipeline run."""

    domain: ProcessingDomain
    server_id: UUID | None = None
    tool_id: UUID | None = None
    tool_name: str | None = Field(default=None, min_length=1, max_length=160)
    agent_identity: str = Field(default="data_processing_engine", min_length=2, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)
    bypass_cache: bool = False
    raw_record_id: UUID | None = None
    supersedes_raw_record_id: UUID | None = None
    source_id: UUID | None = None
    company_id: UUID | None = None
    security_id: UUID | None = None
    target_currency: str | None = Field(default=None, min_length=3, max_length=10)
    exchange_rate: ExchangeRateSpec | None = None
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=160)
    processing_version: str = Field(default="1.0.0", min_length=1, max_length=32)

    @field_validator("agent_identity")
    @classmethod
    def _normalize_agent(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("target_currency")
    @classmethod
    def _normalize_currency(cls, value: str | None) -> str | None:
        return value.strip().upper() if value else None

    @model_validator(mode="after")
    def _validate_acquisition_or_reprocess(self) -> "ProcessingRunCreateRequest":
        if self.raw_record_id is None and (
            self.server_id is None or (self.tool_id is None and self.tool_name is None)
        ):
            raise ValueError(
                "Either raw_record_id or (server_id and tool_id/tool_name) must be provided"
            )
        return self


class ExtractedFinancialFact(BaseModel):
    """Intermediate extracted SEC or financial statement fact before normalization."""

    metric_label: str
    taxonomy_tag: str | None = None
    taxonomy_namespace: str | None = None
    is_company_extension: bool = False
    statement_type: StatementType | None = None
    value_raw: Any
    unit_raw: str | None = None
    currency_raw: str | None = None
    reporting_period_type: ReportingPeriodType | str | None = None
    fiscal_year: int | None = None
    fiscal_period: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    filing_date: date | None = None
    publication_date: date | None = None
    accession_number: str | None = None
    form_type: str | None = None
    frame: str | None = None
    cik: str | None = None
    entity_name: str | None = None
    sign_convention: Literal["as_reported", "outflow_positive", "parentheses_negative"] = (
        "as_reported"
    )
    methodology_notes: str | None = None
    is_ytd: bool = False
    raw_context: dict[str, Any] = Field(default_factory=dict)


class ExtractedMarketObservation(BaseModel):
    """Intermediate extracted OHLCV market observation before normalization."""

    ticker: str
    exchange: str | None = None
    observation_timestamp: datetime | str
    open_raw: Any
    high_raw: Any
    low_raw: Any
    close_raw: Any
    adjusted_close_raw: Any | None = None
    volume_raw: Any | None = None
    currency_raw: str | None = None
    frequency: str = "daily"
    publication_date: date | None = None
    provider_metadata: dict[str, Any] = Field(default_factory=dict)


class ExtractedEconomicObservation(BaseModel):
    """Intermediate extracted macroeconomic indicator observation."""

    indicator_code: str
    indicator_name: str | None = None
    country_code: str | None = None
    geographic_scope: str = "country"
    observation_period: str
    period_start: date | None = None
    period_end: date | None = None
    value_raw: Any
    unit_raw: str | None = None
    currency_raw: str | None = None
    frequency: str = "quarterly"
    publication_date: date | None = None
    revision_number: int = 1
    methodology_notes: str | None = None


class ExtractionBatchResult(BaseModel):
    """Container preserving extracted items plus per-record malformed errors."""

    domain: ProcessingDomain
    financial_facts: list[ExtractedFinancialFact] = Field(default_factory=list)
    market_observations: list[ExtractedMarketObservation] = Field(default_factory=list)
    economic_observations: list[ExtractedEconomicObservation] = Field(default_factory=list)
    record_errors: list[dict[str, Any]] = Field(default_factory=list)


class MetricMappingResult(BaseModel):
    """Result of mapping a provider label/taxonomy tag to the canonical metric registry."""

    original_label: str
    taxonomy_tag: str | None = None
    canonical_metric_code: str | None = None
    canonical_metric_name: str | None = None
    metric_type: str = "other"
    statement_type: StatementType | None = None
    classification_status: MappingClassificationStatus
    confidence: Decimal
    mapping_version: str
    notes: str | None = None


class NormalizedFinancialObservation(BaseModel):
    """Normalized financial observation ready for layered validation."""

    domain: ProcessingDomain
    entity_type: str
    metric_mapping: MetricMappingResult | None = None
    statement_type: StatementType | None = None
    reporting_period_type: str | None = None
    fiscal_year: int | None = None
    fiscal_period: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    filing_date: date | None = None
    publication_date: date | None = None
    accession_number: str | None = None
    form_type: str | None = None
    cik: str | None = None
    is_ytd: bool = False
    is_company_extension: bool = False
    methodology_notes: str | None = None
    original_value: Decimal | None = None
    normalized_value: Decimal | None = None
    original_unit: str | None = None
    normalized_unit: str | None = None
    unit_conversion_formula: str | None = None
    original_currency: str | None = None
    normalized_currency: str | None = None
    fx_rate_used: Decimal | None = None
    fx_observation_date: date | None = None
    fx_source: str | None = None
    fx_methodology: str | None = None
    sign_transformation: str | None = None
    # Market & Economic payload specializations
    ticker: str | None = None
    exchange: str | None = None
    observation_timestamp: datetime | None = None
    open_price: Decimal | None = None
    high_price: Decimal | None = None
    low_price: Decimal | None = None
    close_price: Decimal | None = None
    adjusted_close: Decimal | None = None
    volume: Decimal | None = None
    frequency: str | None = None
    indicator_code: str | None = None
    indicator_name: str | None = None
    country_code: str | None = None
    geographic_scope: str | None = None
    observation_period: str | None = None
    revision_number: int = 1
    normalization_errors: list[str] = Field(default_factory=list)
    normalization_warnings: list[str] = Field(default_factory=list)
    transformations: list[dict[str, Any]] = Field(default_factory=list)


class ValidationIssue(BaseModel):
    """Individual validation finding attached to a processed record."""

    rule: str
    severity: Literal["error", "warning", "review"]
    field: str | None = None
    message: str


class ValidationReport(BaseModel):
    """Output of the layered data quality validation engine."""

    validation_status: ValidationOutcomeStatus
    validator_version: str
    validated_at: datetime
    rules_executed: list[str]
    errors: list[ValidationIssue] = Field(default_factory=list)
    warnings: list[ValidationIssue] = Field(default_factory=list)
    unresolved_issues: list[ValidationIssue] = Field(default_factory=list)


class RawDataRecordResponse(BaseModel):
    """Immutable raw provider payload and acquisition metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    source_id: UUID
    evidence_id: UUID | None
    mcp_server_id: UUID | None
    mcp_tool_id: UUID | None
    gateway_execution_id: UUID | None
    provider_code: str
    tool_name: str
    domain: ProcessingDomain
    content_type: str
    content_hash: str
    payload: dict[str, Any]
    original_metadata: dict[str, Any]
    retrieval_timestamp: datetime
    publication_date: date | None
    version: int
    supersedes_raw_record_id: UUID | None
    processing_status: str
    created_by: UUID
    created_at: datetime


class ProcessingStageResponse(BaseModel):
    """Inspectable stage trace for a processing run."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID
    stage_name: str
    stage_order: int
    status: ProcessingStageStatus
    records_in: int
    records_out: int
    records_failed: int
    stage_output: dict[str, Any]
    error_details: dict[str, Any]
    started_at: datetime
    completed_at: datetime | None


class ProcessingRunResponse(BaseModel):
    """Workspace-scoped processing pipeline run metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    idempotency_key: str
    processing_version: str
    domain: ProcessingDomain
    status: ProcessingStatus
    raw_record_id: UUID | None
    source_id: UUID
    gateway_execution_id: UUID | None
    agent_identity: str
    request_parameters: dict[str, Any]
    summary: dict[str, Any]
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class ProcessingRunDetailResponse(ProcessingRunResponse):
    """Full run details including per-stage execution trace."""

    stages: list[ProcessingStageResponse] = Field(default_factory=list)
    idempotent_replay: bool = False


class ValidationResultResponse(BaseModel):
    """Persisted validation audit record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID
    raw_record_id: UUID
    entity_type: str
    entity_id: UUID | None
    validation_status: ValidationOutcomeStatus
    validator_version: str
    rules_executed: list[str]
    errors: list[dict[str, Any]]
    warnings: list[dict[str, Any]]
    unresolved_issues: list[dict[str, Any]]
    observation_snapshot: dict[str, Any]
    validated_at: datetime
    created_at: datetime


class ReconciliationRecordResponse(BaseModel):
    """Persisted financial reconciliation and conflict detection record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    run_id: UUID | None
    entity_type: str
    subject_key: str
    metric_code: str
    period_key: str
    compared_observation_ids: list[str]
    selected_observation_id: UUID | None
    comparison_criteria: dict[str, Any]
    conflict_status: ReconciliationConflictStatus
    rationale: str
    rule_version: str
    reconciled_at: datetime
    created_at: datetime


SupportedCalculationMetric = Literal[
    "gross_profit_margin",
    "operating_margin",
    "net_profit_margin",
    "return_on_assets",
    "return_on_equity",
    "current_ratio",
    "quick_ratio",
    "debt_to_equity",
    "debt_to_assets",
    "asset_turnover",
    "free_cash_flow",
    "earnings_per_share",
    "price_to_earnings",
]


class CalculationRequest(BaseModel):
    """Request payload for executing a deterministic financial calculation."""

    metric_name: SupportedCalculationMetric
    company_id: UUID | None = None
    security_id: UUID | None = None
    observation_ids: list[UUID] = Field(default_factory=list)
    input_observation_map: dict[str, UUID] = Field(default_factory=dict)
    formula_variant: str = Field(default="standard", min_length=2, max_length=40)

    @model_validator(mode="after")
    def _require_inputs(self) -> "CalculationRequest":
        if not self.observation_ids and not self.input_observation_map:
            raise ValueError("Provide observation_ids or input_observation_map")
        return self


class CalculationRecordResponse(BaseModel):
    """Persisted deterministic calculation output and input provenance."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    company_id: UUID | None
    security_id: UUID | None
    metric_name: str
    formula: str
    formula_version: str
    status: CalculationStatus
    input_observation_ids: list[str]
    input_values: dict[str, Any]
    input_units: dict[str, str]
    reporting_periods: dict[str, Any]
    currency: str | None
    output_value: Decimal | None
    output_unit: str | None
    validation_status: str
    warnings: list[str]
    error_message: str | None
    evidence_id: UUID | None
    calculated_by: UUID
    calculated_at: datetime
    created_at: datetime


class LineageNodeResponse(BaseModel):
    """Single provenance lineage link for an observation, run, or calculation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID | None
    entity_type: str
    entity_id: UUID
    source_id: UUID | None
    evidence_id: UUID | None
    raw_record_id: UUID | None
    gateway_execution_id: UUID | None
    validation_result_id: UUID | None
    reconciliation_id: UUID | None
    calculation_id: UUID | None
    parent_entity_type: str | None
    parent_entity_id: UUID | None
    transformations: list[dict[str, Any]]
    lineage_version: str
    created_at: datetime


class ProvenanceLineageResponse(BaseModel):
    """End-to-end reconstructable lineage graph answering origin and transformations."""

    workspace_id: UUID
    entity_type: str
    entity_id: UUID
    lineage_links: list[LineageNodeResponse]
    raw_records: list[RawDataRecordResponse]
    validation_results: list[ValidationResultResponse]
    reconciliation_records: list[ReconciliationRecordResponse]
    calculations: list[CalculationRecordResponse]
    evidence_ids: list[UUID]
    source_ids: list[UUID]
    gateway_execution_ids: list[UUID]
