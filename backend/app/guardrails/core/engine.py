"""Centralized GuardrailsEngine coordinating input, execution, and output enforcement."""

from datetime import UTC, datetime
from typing import Any

from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailStage,
)
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.contracts import GuardrailEvaluationResult
from app.guardrails.core.exceptions import GuardrailViolationError
from app.guardrails.policies.policy_registry import GuardrailPolicyRegistry
from app.guardrails.policies.tool_access_policy import evaluate_tool_access_policy
from app.guardrails.validators.input_validator import validate_research_input
from app.guardrails.validators.output_validator import validate_agent_output
from app.schemas.orchestration import AgentOutput, ResearchRunCreateRequest


class GuardrailsEngine:
    """Single backend enforcement facade for FinPilot safety and quality policies."""

    def __init__(self, policy_registry: GuardrailPolicyRegistry | None = None) -> None:
        self.policy_registry = policy_registry or GuardrailPolicyRegistry()

    @property
    def policy_version(self) -> str:
        """Return active guardrail policy suite version."""
        return self.policy_registry.version

    def check_input(
        self,
        payload: ResearchRunCreateRequest,
        context: GuardrailContext,
        *,
        raise_on_block: bool = False,
    ) -> GuardrailEvaluationResult:
        """Evaluate input guardrails against research request and authorization context."""
        result = validate_research_input(payload, context, policy_version=self.policy_version)
        if raise_on_block and not result.allowed:
            raise GuardrailViolationError(result)
        return result

    def check_execution(
        self,
        context: GuardrailContext,
        *,
        tool_name: str | None = None,
        retrieved_payload: Any = None,
        raise_on_block: bool = False,
    ) -> GuardrailEvaluationResult:
        """Evaluate execution-time tool allowlists and untrusted payload injection rules."""
        violations = evaluate_tool_access_policy(
            context=context,
            tool_name=tool_name,
            retrieved_payload=retrieved_payload,
            policy_version=self.policy_version or GUARDRAIL_POLICY_SUITE_VERSION,
        )
        blocking = [v for v in violations if v.decision == GuardrailDecision.BLOCK]
        warnings = [v for v in violations if v.decision == GuardrailDecision.WARN]
        decision = (
            GuardrailDecision.BLOCK
            if blocking
            else GuardrailDecision.WARN
            if warnings
            else GuardrailDecision.ALLOW
        )
        result = GuardrailEvaluationResult(
            stage=GuardrailStage.EXECUTION,
            decision=decision,
            allowed=not blocking,
            policy_version=self.policy_version,
            violations=violations,
            warnings=warnings,
            evaluated_at=datetime.now(tz=UTC),
        )
        if raise_on_block and not result.allowed:
            raise GuardrailViolationError(result)
        return result

    def check_output(
        self,
        output: AgentOutput,
        context: GuardrailContext,
        *,
        raise_on_block: bool = False,
    ) -> GuardrailEvaluationResult:
        """Evaluate output guardrails against structured AgentOutput and provenance context."""
        result = validate_agent_output(output, context, policy_version=self.policy_version)
        if raise_on_block and not result.allowed:
            raise GuardrailViolationError(result)
        return result
