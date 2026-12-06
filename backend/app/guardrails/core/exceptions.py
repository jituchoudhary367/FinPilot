"""Custom exceptions raised by FinPilot guardrail enforcement."""

from app.guardrails.core.contracts import GuardrailEvaluationResult


class GuardrailViolationError(Exception):
    """Raised when one or more blocking guardrail policies reject an action or output."""

    def __init__(self, result: GuardrailEvaluationResult) -> None:
        self.result = result
        blocking = result.blocking_violations
        summary = "; ".join(f"[{v.rule_code}] {v.message}" for v in blocking[:3])
        if len(blocking) > 3:
            summary += f" (+{len(blocking) - 3} more)"
        super().__init__(summary or "Guardrail policy violation")
