"""Typed contracts for claim extraction, evidence provenance verification, & math checks."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.quality_types import VERIFIER_VERSION, ClaimCategory, VerificationStatus


class ExtractedClaim(BaseModel):
    """Structured factual, numeric, interpretive, or scenario claim from an AgentOutput."""

    claim_id: str
    research_id: UUID
    agent_id: str
    agent_version: str
    agent_type: str
    claim_text: str
    claim_type: str  # observed_fact | derived_metric | interpretation | unverified_claim
    claim_category: ClaimCategory
    entity_reference: str | None = None
    metric_reference: str | None = None
    claimed_value: Decimal | None = None
    evidence_references: list[UUID] = Field(default_factory=list)
    calculation_references: list[UUID] = Field(default_factory=list)
    period: str | None = None
    unit: str | None = None
    currency: str | None = None
    source_timestamp: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class NumericalComparison(BaseModel):
    """Comparison between agent-reported figure and deterministic Phase 5 calculation."""

    metric_name: str
    claimed_value: str | None = None
    expected_value: str | None = None
    unit: str | None = None
    currency: str | None = None
    period: str | None = None
    within_tolerance: bool
    relative_diff: str | None = None
    formula_verified: str | None = None
    discrepancy_reason: str | None = None


class ClaimVerificationResult(BaseModel):
    """Auditable per-claim outcome preserving uncertainty and discrepancy details."""

    claim_id: str
    research_id: UUID
    agent_id: str
    agent_version: str
    agent_type: str
    claim_text: str
    claim_type: str
    claim_category: ClaimCategory
    entity_reference: str | None = None
    metric_reference: str | None = None
    period: str | None = None
    unit: str | None = None
    currency: str | None = None
    source_timestamp: datetime | None = None
    evidence_ids: list[UUID] = Field(default_factory=list)
    calculation_ids: list[UUID] = Field(default_factory=list)
    verification_status: VerificationStatus
    evidence_examined: list[dict[str, Any]] = Field(default_factory=list)
    numerical_comparison: NumericalComparison | None = None
    discrepancy_details: str | None = None
    verification_method: str
    verifier_version: str = VERIFIER_VERSION
    verified_at: datetime
    remaining_uncertainty: str | None = None


class VerificationReport(BaseModel):
    """Aggregated factual, provenance, source-freshness, and math verification report."""

    research_id: UUID
    verifier_version: str = VERIFIER_VERSION
    total_claims: int = 0
    verified_count: int = 0
    partially_verified_count: int = 0
    unsupported_count: int = 0
    contradicted_count: int = 0
    unverifiable_count: int = 0
    not_applicable_count: int = 0
    results: list[ClaimVerificationResult] = Field(default_factory=list)
    numerical_discrepancies: list[dict[str, Any]] = Field(default_factory=list)
    missing_evidence: list[dict[str, Any]] = Field(default_factory=list)
    stale_evidence: list[dict[str, Any]] = Field(default_factory=list)
    conflicting_observations: list[dict[str, Any]] = Field(default_factory=list)
