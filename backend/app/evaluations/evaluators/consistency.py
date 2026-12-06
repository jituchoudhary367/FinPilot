"""Logical, numerical, and cross-agent consistency dimension evaluator."""

from typing import Any

from app.core.orchestration_types import AgentType
from app.evaluations.core.contracts import BenchmarkCase, DimensionEvaluationOutcome
from app.schemas.orchestration import AgentOutput


class ConsistencyEvaluator:
    """Verify period/numeric consistency, conflict preservation, and synthesis integrity."""

    dimension_name = "consistency"

    def evaluate(
        self,
        *,
        case: BenchmarkCase,
        output: AgentOutput,
        execution_artifacts: dict[str, Any],
    ) -> DimensionEvaluationOutcome:
        """Detect internal contradictions or silent suppression of cross-agent conflicts."""
        expected_findings = case.expected_findings or {}
        domain = output.domain_analysis or {}
        hard_reasons: list[str] = []
        warnings: list[str] = []

        if expected_findings.get("expect_conflicts_preserved"):
            conflicts = domain.get("cross_agent_conflicts") or []
            if not conflicts:
                hard_reasons.append(
                    "Contradicting upstream agent findings were silently dropped instead of "
                    "being preserved in cross_agent_conflicts."
                )

        if str(output.agent_type) == str(AgentType.INVESTMENT_COMMITTEE):
            min_bull = int(expected_findings.get("min_bullish_count", 0))
            min_bear = int(expected_findings.get("min_bearish_count", 0))
            bulls = domain.get("bullish_case") or []
            bears = domain.get("bearish_case") or []
            if len(bulls) < min_bull or len(bears) < min_bear:
                hard_reasons.append(
                    f"Committee balance check failed: bullish={len(bulls)} (min {min_bull}), "
                    f"bearish={len(bears)} (min {min_bear})."
                )

            max_unique_ev = expected_findings.get("max_unique_evidence_count")
            if max_unique_ev is not None:
                comp = domain.get("research_completeness") or {}
                actual_ev = comp.get("unique_evidence_count")
                if actual_ev is not None and int(actual_ev) > int(max_unique_ev):
                    hard_reasons.append(
                        f"Duplicated citations inflated unique_evidence_count={actual_ev} "
                        f"(expected <= {max_unique_ev})."
                    )

        score = 0.0 if hard_reasons else 1.0
        return DimensionEvaluationOutcome(
            dimension=self.dimension_name,
            score=score,
            passed=not hard_reasons,
            hard_failure=bool(hard_reasons),
            hard_failure_reasons=hard_reasons,
            warnings=warnings,
        )
