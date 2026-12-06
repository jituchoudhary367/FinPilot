"""Evaluator registry managing FinPilot's eight independent evaluation dimensions."""

from app.evaluations.core.evaluator import BaseDimensionEvaluator
from app.evaluations.evaluators.completeness import CompletenessEvaluator
from app.evaluations.evaluators.consistency import ConsistencyEvaluator
from app.evaluations.evaluators.evidence_quality import EvidenceQualityEvaluator
from app.evaluations.evaluators.factuality import FactualityEvaluator
from app.evaluations.evaluators.numerical_accuracy import NumericalAccuracyEvaluator
from app.evaluations.evaluators.policy_compliance import PolicyComplianceEvaluator
from app.evaluations.evaluators.reasoning_quality import ReasoningQualityEvaluator
from app.evaluations.evaluators.risk_detection import RiskDetectionEvaluator


class EvaluatorRegistry:
    """Registry storing orthogonal evaluation dimension scorers."""

    def __init__(self) -> None:
        self._evaluators: dict[str, BaseDimensionEvaluator] = {}

    def register(self, evaluator: BaseDimensionEvaluator) -> None:
        """Register an evaluator keyed by its dimension_name."""
        self._evaluators[evaluator.dimension_name] = evaluator

    def all(self) -> list[BaseDimensionEvaluator]:
        """Return registered evaluators in registration order."""
        return list(self._evaluators.values())

    def get(self, name: str) -> BaseDimensionEvaluator | None:
        """Look up a specific evaluator by dimension name."""
        return self._evaluators.get(name)


def build_default_evaluator_registry() -> EvaluatorRegistry:
    """Create the default registry with all 8 quality evaluation dimensions."""
    reg = EvaluatorRegistry()
    reg.register(FactualityEvaluator())
    reg.register(NumericalAccuracyEvaluator())
    reg.register(EvidenceQualityEvaluator())
    reg.register(ReasoningQualityEvaluator())
    reg.register(RiskDetectionEvaluator())
    reg.register(CompletenessEvaluator())
    reg.register(ConsistencyEvaluator())
    reg.register(PolicyComplianceEvaluator())
    return reg
