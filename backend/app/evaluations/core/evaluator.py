"""Base protocol for evaluation dimension scorers."""

from typing import Any, Protocol

from app.evaluations.core.contracts import BenchmarkCase, DimensionEvaluationOutcome
from app.schemas.orchestration import AgentOutput


class BaseDimensionEvaluator(Protocol):
    """Deterministic or hybrid evaluator scoring one orthogonal quality dimension."""

    dimension_name: str

    def evaluate(
        self,
        *,
        case: BenchmarkCase,
        output: AgentOutput,
        execution_artifacts: dict[str, Any],
    ) -> DimensionEvaluationOutcome:
        """Evaluate an agent/workflow output against benchmark expectations."""
        ...
