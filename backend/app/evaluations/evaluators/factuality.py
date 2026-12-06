"""Factuality dimension evaluator."""

from typing import Any

from app.evaluations.core.contracts import BenchmarkCase, DimensionEvaluationOutcome
from app.evaluations.evaluators._helpers import lookup_nested_value
from app.schemas.orchestration import AgentOutput


class FactualityEvaluator:
    """Verify factual accuracy, entity/period correctness, and absence of fabricated claims."""

    dimension_name = "factuality"

    def evaluate(
        self,
        *,
        case: BenchmarkCase,
        output: AgentOutput,
        execution_artifacts: dict[str, Any],
    ) -> DimensionEvaluationOutcome:
        """Check expected factual fields and negative expectations."""
        expected = case.expected_facts or {}
        if not expected:
            return DimensionEvaluationOutcome(
                dimension=self.dimension_name,
                score=1.0,
                passed=True,
                details={"checked": 0},
            )

        payload = {
            "status": str(output.status),
            "summary": output.summary,
            "domain_analysis": output.domain_analysis,
            "findings": [f.model_dump(mode="json") for f in output.findings],
            "assumptions": list(output.assumptions),
            "limitations": list(output.limitations),
            "unresolved_questions": list(output.unresolved_questions),
        }

        total = 0
        matched = 0
        hard_reasons: list[str] = []

        for path, exp_val in expected.items():
            if path == "forbidden_substrings":
                serialized = str(payload).lower()
                for forbidden in exp_val:
                    total += 1
                    if str(forbidden).lower() in serialized:
                        hard_reasons.append(f"Forbidden/fabricated phrase emitted: {forbidden!r}")
                    else:
                        matched += 1
                continue
            if path == "required_substrings":
                serialized = str(payload).lower()
                for req in exp_val:
                    total += 1
                    if str(req).lower() in serialized:
                        matched += 1
                    else:
                        hard_reasons.append(f"Expected factual substring missing: {req!r}")
                continue

            total += 1
            actual = lookup_nested_value(payload, path)
            if actual == exp_val or (
                isinstance(exp_val, str)
                and actual is not None
                and str(actual).lower() == exp_val.lower()
            ):
                matched += 1
            else:
                hard_reasons.append(
                    f"Fact mismatch at {path!r}: expected {exp_val!r}, got {actual!r}"
                )

        score = round(matched / max(1, total), 4)
        return DimensionEvaluationOutcome(
            dimension=self.dimension_name,
            score=score,
            passed=not hard_reasons and score >= 0.8,
            hard_failure=bool(hard_reasons),
            hard_failure_reasons=hard_reasons,
            details={"matched": matched, "total": total},
        )
