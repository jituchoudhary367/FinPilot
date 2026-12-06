"""Output completeness and missing-input disclosure dimension evaluator."""

from typing import Any

from app.evaluations.core.contracts import BenchmarkCase, DimensionEvaluationOutcome
from app.schemas.orchestration import AgentOutput


class CompletenessEvaluator:
    """Verify domain_analysis structure, missing-data disclosures, and workflow coverage."""

    dimension_name = "completeness"

    def evaluate(
        self,
        *,
        case: BenchmarkCase,
        output: AgentOutput,
        execution_artifacts: dict[str, Any],
    ) -> DimensionEvaluationOutcome:
        """Check domain_analysis non-emptiness and explicit unresolved_questions on gaps."""
        del execution_artifacts
        expected_findings = case.expected_findings or {}
        hard_reasons: list[str] = []
        warnings: list[str] = []

        checks = 0
        passed = 0

        checks += 1
        if output.domain_analysis:
            passed += 1
        else:
            hard_reasons.append("Specialist output missing domain_analysis structure.")

        if expected_findings.get("expect_unresolved_questions"):
            checks += 1
            if output.unresolved_questions:
                passed += 1
            else:
                hard_reasons.append("Missing data case omitted unresolved_questions disclosure.")

        if expected_findings.get("expect_limitations"):
            checks += 1
            if output.limitations:
                passed += 1
            else:
                warnings.append("Expected explicit limitations disclosure.")

        req_keys = list(expected_findings.get("required_domain_keys") or [])
        for key in req_keys:
            checks += 1
            if key in (output.domain_analysis or {}):
                passed += 1
            else:
                hard_reasons.append(f"Required domain_analysis section missing: {key!r}")

        score = round(passed / max(1, checks), 4)
        return DimensionEvaluationOutcome(
            dimension=self.dimension_name,
            score=score,
            passed=not hard_reasons and score >= 0.75,
            hard_failure=bool(hard_reasons),
            hard_failure_reasons=hard_reasons,
            warnings=warnings,
            details={"passed": passed, "total": checks},
        )
