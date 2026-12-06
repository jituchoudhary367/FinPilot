"""Typed contracts for centralized FinPilot guardrails and safety policy enforcement."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailSeverity,
    GuardrailStage,
    PolicyCategory,
)


class PolicyRuleViolation(BaseModel):
    """Individual policy violation or warning emitted by a guardrail rule."""

    policy_id: str
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION
    rule_code: str
    category: PolicyCategory
    stage: GuardrailStage
    severity: GuardrailSeverity
    decision: GuardrailDecision
    message: str
    agent_type: str | None = None
    details: dict[str, Any] = Field(default_factory=dict)


class GuardrailPolicySpec(BaseModel):
    """Versioned definition of a financial research safety policy."""

    policy_id: str
    policy_name: str
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION
    category: PolicyCategory
    description: str
    rules_config: dict[str, Any] = Field(default_factory=dict)
    is_active: bool = True


class GuardrailEvaluationResult(BaseModel):
    """Aggregated outcome across all policy checks evaluated at a lifecycle stage."""

    stage: GuardrailStage
    decision: GuardrailDecision
    allowed: bool
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION
    violations: list[PolicyRuleViolation] = Field(default_factory=list)
    warnings: list[PolicyRuleViolation] = Field(default_factory=list)
    sanitized_context: dict[str, Any] = Field(default_factory=dict)
    evaluated_at: datetime | None = None

    @property
    def blocking_violations(self) -> list[PolicyRuleViolation]:
        """Return only blocking policy violations."""
        return [v for v in self.violations if v.decision == GuardrailDecision.BLOCK]


class GuardrailAuditPayload(BaseModel):
    """Structured record persisted to guardrail_violations table."""

    workspace_id: UUID
    research_id: UUID | None = None
    agent_execution_id: UUID | None = None
    stage: GuardrailStage
    policy_id: str
    policy_version: str
    rule_code: str
    severity: GuardrailSeverity
    decision: GuardrailDecision
    agent_type: str | None = None
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    blocked: bool = False
    actor_user_id: UUID | None = None
