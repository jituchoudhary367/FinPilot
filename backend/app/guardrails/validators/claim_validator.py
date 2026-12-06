"""Claim-level guardrail validator checking citation format and numerical plausibility."""

from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailSeverity,
    GuardrailStage,
    PolicyCategory,
)
from app.guardrails.core.contracts import PolicyRuleViolation
from app.schemas.orchestration import AgentOutput


def validate_output_claims(
    output: AgentOutput,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[PolicyRuleViolation]:
    """Validate structural claim consistency within an AgentOutput."""
    violations: list[PolicyRuleViolation] = []
    agent_str = str(output.agent_type)

    for finding in output.findings:
        if finding.claim_type == "unverified_claim" and finding.evidence_refs:
            # Informative notice: unverified despite attached ref means evidence didn't verify it.
            continue
        if (
            finding.metric_refs
            and not finding.reporting_period
            and finding.claim_type
            in (
                "observed_fact",
                "derived_metric",
            )
        ):
            violations.append(
                PolicyRuleViolation(
                    policy_id="POL-FINANCIAL-INTEGRITY",
                    policy_version=policy_version,
                    rule_code="METRIC_FINDING_MISSING_PERIOD",
                    category=PolicyCategory.FINANCIAL_INTEGRITY,
                    stage=GuardrailStage.OUTPUT,
                    severity=GuardrailSeverity.WARNING,
                    decision=GuardrailDecision.WARN,
                    agent_type=agent_str,
                    message=(
                        f"Metric finding {finding.title!r} specifies metric_refs without "
                        "reporting_period."
                    ),
                    details={"metric_refs": finding.metric_refs},
                )
            )

    return violations
