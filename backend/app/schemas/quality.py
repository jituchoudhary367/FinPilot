"""Pydantic v2 request and response schemas for Guardrails, Evaluations, & Research QA APIs."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.quality_types import (
    EvaluationMode,
    FeedbackCategory,
    FeedbackSeverity,
)


class GuardrailPolicyResponse(BaseModel):
    """Serialized versioned financial safety policy."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    policy_id: str
    policy_name: str
    policy_version: str
    category: str
    description: str
    rules_config: dict[str, Any]
    is_active: bool
    created_at: datetime


class GuardrailViolationResponse(BaseModel):
    """Serialized guardrail violation or warning event."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    research_id: UUID | None = None
    agent_execution_id: UUID | None = None
    stage: str
    policy_id: str
    policy_version: str
    rule_code: str
    severity: str
    decision: str
    agent_type: str | None = None
    message: str
    details: dict[str, Any]
    blocked: bool
    actor_user_id: UUID | None = None
    created_at: datetime


class QualityGateOutcomeResponse(BaseModel):
    """Serialized QA quality gate threshold outcome."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    gate_name: str
    metric_name: str
    threshold_value: Decimal | None = None
    observed_value: Decimal | None = None
    severity: str
    is_blocking: bool
    passed: bool
    research_category: str
    policy_version: str
    reason: str
    created_at: datetime


class ClaimVerificationResponse(BaseModel):
    """Serialized per-claim evidence & Phase 5 numerical verification record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    research_id: UUID
    qa_report_id: UUID | None = None
    agent_id: str
    agent_version: str
    claim_id: str
    claim_text: str
    claim_type: str
    claim_category: str
    entity_reference: str | None = None
    metric_reference: str | None = None
    period: str | None = None
    unit: str | None = None
    currency: str | None = None
    source_timestamp: datetime | None = None
    evidence_ids: list[str]
    calculation_ids: list[str]
    verification_status: str
    numerical_comparison: dict[str, Any] | None = None
    discrepancy_details: str | None = None
    verification_method: str
    verifier_version: str
    remaining_uncertainty: str | None = None
    created_at: datetime


class ResearchQAReportResponse(BaseModel):
    """Complete Research QA report including gate outcomes."""

    model_config = ConfigDict(from_attributes=True)

    qa_id: UUID = Field(validation_alias="id")
    workspace_id: UUID
    research_id: UUID
    workflow_id: UUID | None = None
    qa_version: int
    rerun_reason: str | None = None
    qa_status: str
    overall_score: Decimal | None = None
    dimension_scores: dict[str, Any]
    hard_failures: list[dict[str, Any]]
    warnings: list[dict[str, Any]]
    verified_claims: int
    unsupported_claims: int
    contradicted_claims: int
    unverifiable_claims: int
    numerical_discrepancies: list[dict[str, Any]]
    missing_evidence: list[dict[str, Any]]
    consistency_issues: list[dict[str, Any]]
    policy_violations: list[dict[str, Any]]
    completeness_issues: list[dict[str, Any]]
    agent_level_results: dict[str, Any]
    quality_gate_results: list[QualityGateOutcomeResponse] = Field(default_factory=list)
    policy_version: str
    evaluation_version: str
    qa_latency_ms: int
    created_at: datetime


class ResearchQARunRequest(BaseModel):
    """Optional request parameters for re-running QA verification."""

    rerun_reason: str | None = Field(default=None, max_length=500)


class ResearchVerificationSummaryResponse(BaseModel):
    """Aggregated claim verification and QA summary for a research run."""

    research_id: UUID
    qa_report: ResearchQAReportResponse | None = None
    total_claims: int
    verified_claims: int
    partially_verified_claims: int
    unsupported_claims: int
    contradicted_claims: int
    unverifiable_claims: int
    not_applicable_claims: int
    claims: list[ClaimVerificationResponse]


class EvaluationDatasetResponse(BaseModel):
    """Versioned benchmark dataset catalog response."""

    dataset_key: str
    name: str
    dataset_version: str
    agent_type: str | None = None
    research_category: str | None = None
    description: str
    case_count: int
    checksum: str


class EvaluationRunCreateRequest(BaseModel):
    """Payload to trigger a reproducible automated evaluation run."""

    dataset_key: str | None = Field(default=None, max_length=80)
    agent_type: str | None = Field(default=None, max_length=64)
    evaluation_mode: EvaluationMode = EvaluationMode.AGENT
    tags: list[str] = Field(default_factory=list)
    agent_version: str | None = Field(default="1.0.0", max_length=32)
    prompt_version: str | None = Field(default="2026.12.v1", max_length=32)
    model_provider: str = Field(default="deterministic", max_length=48)
    model_version: str = Field(default="phase7-analytic-v1", max_length=80)


class EvaluationCaseResultResponse(BaseModel):
    """Serialized individual benchmark case evaluation outcome."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    case_id: str
    agent_type: str | None = None
    research_category: str | None = None
    difficulty: str
    tags: list[str]
    passed: bool
    hard_failure: bool
    dimension_scores: dict[str, Any]
    hard_failure_reasons: list[str]
    warnings: list[str]
    duration_ms: int
    created_at: datetime


class EvaluationRunResponse(BaseModel):
    """Serialized evaluation run summary."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    dataset_id: UUID
    dataset_key: str
    dataset_version: str
    evaluation_mode: str
    target_agent_type: str | None = None
    agent_version: str | None = None
    prompt_version: str | None = None
    model_provider: str | None = None
    model_version: str | None = None
    guardrail_policy_version: str
    evaluation_code_version: str
    execution_config: dict[str, Any]
    status: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    hard_failure_count: int
    dimension_summary: dict[str, Any]
    started_at: datetime
    completed_at: datetime | None = None
    created_at: datetime


class EvaluationRunDetailResponse(EvaluationRunResponse):
    """Detailed evaluation run with all case-level outcomes."""

    case_results: list[EvaluationCaseResultResponse] = Field(default_factory=list)


class RegressionCompareRequest(BaseModel):
    """Request comparing a candidate evaluation run against a baseline run."""

    baseline_run_id: UUID
    candidate_run_id: UUID


class RegressionComparisonResponse(BaseModel):
    """Serialized regression comparison record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    baseline_run_id: UUID
    candidate_run_id: UUID
    regression_detected: bool
    severity: str
    metric_deltas: dict[str, Any]
    regressions: list[dict[str, Any]]
    improvements: list[dict[str, Any]]
    summary: str
    created_at: datetime


class QualityFeedbackCreateRequest(BaseModel):
    """Request submitting an auditable quality feedback record."""

    research_id: UUID
    report_id: UUID | None = None
    agent_output_id: UUID | None = None
    agent_type: str | None = Field(default=None, max_length=64)
    claim_id: str | None = Field(default=None, max_length=120)
    feedback_category: FeedbackCategory
    severity: FeedbackSeverity = FeedbackSeverity.MEDIUM
    comment: str = Field(min_length=5, max_length=4000)
    suggested_correction: dict[str, Any] | None = None


class QualityFeedbackResponse(BaseModel):
    """Serialized auditable quality feedback record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    workspace_id: UUID
    research_id: UUID
    report_id: UUID | None = None
    agent_output_id: UUID | None = None
    agent_type: str | None = None
    claim_id: str | None = None
    feedback_category: str
    severity: str
    comment: str
    suggested_correction: dict[str, Any] | None = None
    review_status: str
    submitted_by_user_id: UUID
    created_at: datetime


class QualityMetricsResponse(BaseModel):
    """Aggregated workspace quality, verification, guardrail, and evaluation metrics."""

    workspace_id: UUID
    total_qa_reports: int
    qa_status_counts: dict[str, int]
    qa_pass_rate: float
    total_verified_claims: int
    total_unsupported_claims: int
    total_contradicted_claims: int
    total_unverifiable_claims: int
    guardrail_violation_count: int
    guardrail_blocked_count: int
    evaluation_run_count: int
    latest_evaluation_pass_rate: float | None = None
    feedback_count: int
    average_qa_latency_ms: float | None = None
