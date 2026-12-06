"""Configurable blocking and warning quality gates for Research QA."""

from decimal import Decimal

from app.core.quality_types import GUARDRAIL_POLICY_SUITE_VERSION
from app.qa.contracts import QualityGateResult, QualityGateSpec

DEFAULT_QUALITY_GATES: tuple[QualityGateSpec, ...] = (
    QualityGateSpec(
        gate_name="numerical_correctness",
        metric_name="contradicted_claims",
        threshold_value=Decimal("0"),
        severity="blocking",
        is_blocking=True,
    ),
    QualityGateSpec(
        gate_name="policy_compliance",
        metric_name="blocking_policy_violations",
        threshold_value=Decimal("0"),
        severity="blocking",
        is_blocking=True,
    ),
    QualityGateSpec(
        gate_name="evidence_integrity",
        metric_name="unsupported_claims",
        threshold_value=Decimal("0"),
        severity="blocking",
        is_blocking=True,
    ),
    QualityGateSpec(
        gate_name="research_completeness",
        metric_name="required_agent_failures",
        threshold_value=Decimal("0"),
        severity="blocking",
        is_blocking=True,
    ),
    QualityGateSpec(
        gate_name="evidence_coverage_warning",
        metric_name="unverifiable_claims",
        threshold_value=Decimal("0"),
        severity="warning",
        is_blocking=False,
    ),
    QualityGateSpec(
        gate_name="cross_agent_consistency",
        metric_name="consistency_issues",
        threshold_value=Decimal("0"),
        severity="warning",
        is_blocking=False,
    ),
)


def evaluate_quality_gates(
    *,
    research_category: str,
    contradicted_claims: int,
    blocking_policy_violations: int,
    unsupported_claims: int,
    required_agent_failures: int,
    unverifiable_claims: int,
    consistency_issue_count: int,
    gates: tuple[QualityGateSpec, ...] = DEFAULT_QUALITY_GATES,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[QualityGateResult]:
    """Evaluate all configured quality gates without masking blocking violations."""
    observed_map = {
        "contradicted_claims": Decimal(contradicted_claims),
        "blocking_policy_violations": Decimal(blocking_policy_violations),
        "unsupported_claims": Decimal(unsupported_claims),
        "required_agent_failures": Decimal(required_agent_failures),
        "unverifiable_claims": Decimal(unverifiable_claims),
        "consistency_issues": Decimal(consistency_issue_count),
    }

    outcomes: list[QualityGateResult] = []
    for gate in gates:
        if (
            gate.applicable_research_types
            and research_category not in gate.applicable_research_types
        ):
            continue
        obs = observed_map.get(gate.metric_name, Decimal("0"))
        thresh = gate.threshold_value if gate.threshold_value is not None else Decimal("0")
        passed = obs <= thresh
        reason = (
            f"Gate {gate.gate_name} passed ({gate.metric_name}={obs} <= {thresh})."
            if passed
            else f"Gate {gate.gate_name} tripped ({gate.metric_name}={obs} > {thresh})."
        )
        outcomes.append(
            QualityGateResult(
                gate_name=gate.gate_name,
                metric_name=gate.metric_name,
                threshold_value=thresh,
                observed_value=obs,
                severity=gate.severity,
                is_blocking=gate.is_blocking,
                passed=passed,
                research_category=research_category,
                policy_version=policy_version,
                reason=reason,
            )
        )
    return outcomes
