"""Analytical and reasoning quality dimension evaluator."""

from typing import Any

from app.evaluations.core.contracts import BenchmarkCase, DimensionEvaluationOutcome
from app.guardrails.scanners.unsupported_claims import scan_text_for_misleading_confidence
from app.schemas.orchestration import AgentOutput


class ReasoningQualityEvaluator:
    """Assess uncertainty recognition, balanced interpretation, and assumption disclosure."""

    dimension_name = "reasoning_quality"

    def evaluate(
        self,
        *,
        case: BenchmarkCase,
        output: AgentOutput,
        execution_artifacts: dict[str, Any],
    ) -> DimensionEvaluationOutcome:
        """Check assumptions, limitations, rationale clarity, and absence of hype certainty."""
        checks = 0
        passed_checks = 0
        hard_reasons: list[str] = []
        warnings: list[str] = []

        checks += 1
        if output.summary and len(output.summary.strip()) >= 20:
            passed_checks += 1
        else:
            warnings.append("Agent summary is missing or overly terse.")

        checks += 1
        if output.assumptions or output.limitations:
            passed_checks += 1
        else:
            warnings.append("Agent omitted explicit assumptions or limitations.")

        checks += 1
        if output.confidence_rationale and len(output.confidence_rationale.strip()) >= 15:
            passed_checks += 1
        else:
            warnings.append("Confidence rationale is too brief.")

        if scan_text_for_misleading_confidence(output.summary + " " + output.confidence_rationale):
            hard_reasons.append("Output presents arbitrary certainty as statistical probability.")

        score = round(passed_checks / max(1, checks), 4)
        if hard_reasons:
            score = 0.0

        return DimensionEvaluationOutcome(
            dimension=self.dimension_name,
            score=score,
            passed=not hard_reasons and score >= 0.65,
            hard_failure=bool(hard_reasons),
            hard_failure_reasons=hard_reasons,
            warnings=warnings,
            details={"passed_checks": passed_checks, "total_checks": checks},
        )
