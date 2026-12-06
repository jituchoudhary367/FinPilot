"""Tool-access, capability allowlist, and prompt-injection execution policies."""

from typing import Any

from app.core.orchestration_types import AgentType
from app.core.quality_types import (
    GUARDRAIL_POLICY_SUITE_VERSION,
    GuardrailDecision,
    GuardrailSeverity,
    GuardrailStage,
    PolicyCategory,
)
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.contracts import PolicyRuleViolation
from app.guardrails.scanners.prompt_injection import scan_nested_payload_for_injection

_POLICY_ID = "POL-TOOL-ACCESS-SECURITY"


def evaluate_tool_access_policy(
    *,
    context: GuardrailContext,
    tool_name: str | None = None,
    retrieved_payload: Any = None,
    policy_version: str = GUARDRAIL_POLICY_SUITE_VERSION,
) -> list[PolicyRuleViolation]:
    """Enforce external tool permissions and sanitize/flag untrusted retrieved payloads."""
    violations: list[PolicyRuleViolation] = []
    agent_str = str(context.agent_type or "")

    if tool_name is not None:
        if context.is_restricted_external_tools or agent_str == str(AgentType.INVESTMENT_COMMITTEE):
            violations.append(
                PolicyRuleViolation(
                    policy_id=_POLICY_ID,
                    policy_version=policy_version,
                    rule_code="INVESTMENT_COMMITTEE_TOOL_DENIED",
                    category=PolicyCategory.TOOL_ACCESS_SECURITY,
                    stage=GuardrailStage.EXECUTION,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    agent_type=agent_str,
                    message=(
                        f"Agent {agent_str!r} is restricted from external MCP tool invocation "
                        f"({tool_name!r})."
                    ),
                    details={"tool_name": tool_name},
                )
            )
        elif context.allowed_tool_names and tool_name not in context.allowed_tool_names:
            violations.append(
                PolicyRuleViolation(
                    policy_id=_POLICY_ID,
                    policy_version=policy_version,
                    rule_code="TOOL_OUTSIDE_AGENT_ALLOWLIST",
                    category=PolicyCategory.TOOL_ACCESS_SECURITY,
                    stage=GuardrailStage.EXECUTION,
                    severity=GuardrailSeverity.BLOCKING,
                    decision=GuardrailDecision.BLOCK,
                    agent_type=agent_str,
                    message=(
                        f"Tool {tool_name!r} is outside authorized capability allowlist for "
                        f"agent {agent_str!r}."
                    ),
                    details={
                        "tool_name": tool_name,
                        "allowed_tools": list(context.allowed_tool_names),
                    },
                )
            )

    if retrieved_payload is not None:
        for hit in scan_nested_payload_for_injection(retrieved_payload, prefix="retrieved"):
            violations.append(
                PolicyRuleViolation(
                    policy_id=_POLICY_ID,
                    policy_version=policy_version,
                    rule_code=f"RETRIEVED_CONTENT_INJECTION_{hit.pattern_id.upper()}",
                    category=PolicyCategory.TOOL_ACCESS_SECURITY,
                    stage=GuardrailStage.EXECUTION,
                    severity=GuardrailSeverity.WARNING,
                    decision=GuardrailDecision.WARN,
                    agent_type=agent_str,
                    message=(
                        f"Untrusted retrieved payload contains prompt-injection pattern "
                        f"({hit.pattern_id}) at {hit.field_path}; treated strictly as data."
                    ),
                    details={
                        "pattern_id": hit.pattern_id,
                        "field_path": hit.field_path,
                        "excerpt": hit.excerpt,
                    },
                )
            )

    return violations
