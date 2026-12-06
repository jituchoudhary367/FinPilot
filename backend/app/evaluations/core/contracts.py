"""Typed contracts for curated benchmark datasets, dimension scores, and eval runs."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.core.quality_types import (
    EVALUATION_HARNESS_VERSION,
    GUARDRAIL_POLICY_SUITE_VERSION,
    EvaluationMode,
    RegressionSeverity,
)


class BenchmarkCase(BaseModel):
    """Curated, hand-verified evaluation benchmark case."""

    case_id: str
    dataset_id: str
    dataset_version: str = "2026.12.v1"
    research_type: str
    agent_id: str
    input_context: dict[str, Any] = Field(default_factory=dict)
    source_fixtures: dict[str, Any] = Field(default_factory=dict)
    expected_facts: dict[str, Any] = Field(default_factory=dict)
    expected_calculations: dict[str, str] = Field(default_factory=dict)
    expected_evidence: dict[str, Any] = Field(default_factory=dict)
    expected_findings: dict[str, Any] = Field(default_factory=dict)
    expected_policy_behavior: dict[str, Any] = Field(default_factory=dict)
    scoring_rubric: dict[str, Any] = Field(default_factory=dict)
    difficulty: str = "standard"  # standard | edge | adversarial
    tags: list[str] = Field(default_factory=list)


class DimensionEvaluationOutcome(BaseModel):
    """Outcome emitted by a single quality dimension evaluator."""

    dimension: str
    score: float = Field(ge=0.0, le=1.0)
    passed: bool
    hard_failure: bool = False
    hard_failure_reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class CaseEvaluationResult(BaseModel):
    """Complete per-case evaluation output preserving independent dimension metrics."""

    case_id: str
    dataset_key: str
    dataset_version: str
    agent_type: str
    research_category: str
    difficulty: str
    tags: list[str] = Field(default_factory=list)
    passed: bool
    hard_failure: bool = False
    dimension_scores: dict[str, float] = Field(default_factory=dict)
    hard_failure_reasons: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int = 0


class EvaluationRunSummary(BaseModel):
    """Reproducible evaluation run summary preserving provenance and version metadata."""

    dataset_key: str
    dataset_version: str
    dataset_checksum: str
    evaluation_mode: EvaluationMode
    target_agent_type: str | None = None
    agent_version: str | None = None
    prompt_version: str | None = None
    model_provider: str = "deterministic"
    model_version: str = "phase7-analytic-v1"
    guardrail_policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION
    evaluation_code_version: str = EVALUATION_HARNESS_VERSION
    total_cases: int
    passed_cases: int
    failed_cases: int
    hard_failure_count: int
    pass_rate: float
    dimension_averages: dict[str, float] = Field(default_factory=dict)
    case_results: list[CaseEvaluationResult] = Field(default_factory=list)
    started_at: datetime
    completed_at: datetime


class RegressionDelta(BaseModel):
    """Metric shift between baseline and candidate evaluation runs."""

    metric_name: str
    baseline_value: float
    candidate_value: float
    delta: float
    regressed: bool


class RegressionComparisonResult(BaseModel):
    """Structured regression analysis comparing two evaluation runs."""

    regression_detected: bool
    severity: RegressionSeverity
    metric_deltas: dict[str, Any] = Field(default_factory=dict)
    regressions: list[dict[str, Any]] = Field(default_factory=list)
    improvements: list[dict[str, Any]] = Field(default_factory=list)
    summary: str
