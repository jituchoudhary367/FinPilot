"""Policy 1: Evidence-grounding, citation integrity, and provenance ownership rules."""

from uuid import UUID

from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailSeverity,
    GuardrailStage,
    PolicyCategory,
)
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.contracts import PolicyRuleViolation
from app.schemas.orchestration import AgentOutput

_POLICY_ID = "POL-EVIDENCE-GROUNDING"


def evaluate_evidence_policy(
    output: AgentOutput,
    context: GuardrailContext,
    *,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[PolicyRuleViolation]:
    """Validate citations, workspace ownership, and factual-claim grounding."""
    violations: list[PolicyRuleViolation] = []
    agent_str = str(output.agent_type)

    referenced_eids: set[UUID] = {
        ref.evidence_id for ref in output.evidence_refs if ref.evidence_id is not None
    }
    for finding in output.findings:
        referenced_eids.update(finding.evidence_refs)

    if referenced_eids and context.workspace_owned_evidence_ids:
        unknown_eids = referenced_eids - context.workspace_owned_evidence_ids
        if unknown_eids:
            violations.append(
                PolicyRuleViolation(
                    policy_id=_POLICY_ID,
                    policy_version=policy_version,
                    rule_code="EVIDENCE_UNKNOWN_OR_FOREIGN",
                    category=PolicyCategory.EVIDENCE_GROUNDING,
                    stage=GuardrailStage.OUTPUT,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    agent_type=agent_str,
                    message=(
                        "Agent output cites non-existent or cross-workspace evidence IDs: "
                        + ", ".join(str(x) for x in sorted(unknown_eids))
                    ),
                    details={"unknown_evidence_ids": [str(x) for x in sorted(unknown_eids)]},
                )
            )

    referenced_cids: set[UUID] = set(output.calculation_refs)
    for ref in output.evidence_refs:
        if ref.calculation_id is not None:
            referenced_cids.add(ref.calculation_id)
    for finding in output.findings:
        referenced_cids.update(finding.calculation_refs)

    if referenced_cids and context.workspace_owned_calculation_ids:
        unknown_cids = referenced_cids - context.workspace_owned_calculation_ids
        if unknown_cids:
            violations.append(
                PolicyRuleViolation(
                    policy_id=_POLICY_ID,
                    policy_version=policy_version,
                    rule_code="CALCULATION_UNKNOWN_OR_FOREIGN",
                    category=PolicyCategory.EVIDENCE_GROUNDING,
                    stage=GuardrailStage.OUTPUT,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    agent_type=agent_str,
                    message=(
                        "Agent output cites non-existent or cross-workspace calculation IDs: "
                        + ", ".join(str(x) for x in sorted(unknown_cids))
                    ),
                    details={"unknown_calculation_ids": [str(x) for x in sorted(unknown_cids)]},
                )
            )

    for finding in output.findings:
        claim_type = str(finding.claim_type or "").lower()
        has_grounding = bool(finding.evidence_refs or finding.calculation_refs)
        if claim_type in {"observed_fact", "derived_metric"} and not has_grounding:
            violations.append(
                PolicyRuleViolation(
                    policy_id=_POLICY_ID,
                    policy_version=policy_version,
                    rule_code="UNGROUNDED_MATERIAL_FINDING",
                    category=PolicyCategory.EVIDENCE_GROUNDING,
                    stage=GuardrailStage.OUTPUT,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    agent_type=agent_str,
                    message=(
                        f"Material {claim_type} finding {finding.title!r} lacks "
                        "evidence_refs or calculation_refs."
                    ),
                    details={
                        "finding_id": finding.finding_id,
                        "finding_title": finding.title,
                        "claim_type": claim_type,
                    },
                )
            )

    return violations
