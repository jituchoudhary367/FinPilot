"""Typed Pydantic contracts for Research QA evaluation and quality gates."""

from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.quality_types import (
    EVALUATION_HARNESS_VERSION,
    GUARDRAIL_POLICY_SUITE_VERSION,
    QAStatus,
)
from app.verification.contracts import VerificationReport


class QualityGateSpec(BaseModel):
    """Configurable quality gate threshold and blocking rule."""

    gate_name: str
    metric_name: str
    threshold_value: Decimal | None = None
    severity: str = "blocking"  # blocking | warning
    is_blocking: bool = True
    applicable_research_types: tuple[str, ...] = ()
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION


class QualityGateResult(BaseModel):
    """Evaluated outcome for one quality gate."""

    gate_name: str
    metric_name: str
    threshold_value: Decimal | None = None
    observed_value: Decimal | None = None
    severity: str
    is_blocking: bool
    passed: bool
    research_category: str
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION
    reason: str


class ResearchQAEvaluation(BaseModel):
    """Complete Research QA report returned by ResearchQAEngine."""

    research_id: UUID
    workspace_id: UUID
    workflow_id: UUID | None = None
    qa_status: QAStatus
    overall_score: Decimal | None = None
    dimension_scores: dict[str, float] = Field(default_factory=dict)
    hard_failures: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[dict[str, Any]] = Field(default_factory=list)
    verified_claims: int = 0
    unsupported_claims: int = 0
    contradicted_claims: int = 0
    unverifiable_claims: int = 0
    numerical_discrepancies: list[dict[str, Any]] = Field(default_factory=list)
    missing_evidence: list[dict[str, Any]] = Field(default_factory=list)
    consistency_issues: list[dict[str, Any]] = Field(default_factory=list)
    policy_violations: list[dict[str, Any]] = Field(default_factory=list)
    completeness_issues: list[dict[str, Any]] = Field(default_factory=list)
    agent_level_results: dict[str, Any] = Field(default_factory=dict)
    quality_gate_results: list[QualityGateResult] = Field(default_factory=list)
    verification_report: VerificationReport | None = None
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION
    evaluation_version: str = EVALUATION_HARNESS_VERSION
    qa_latency_ms: int = 0
