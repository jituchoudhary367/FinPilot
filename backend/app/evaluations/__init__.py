"""Automated evaluation harness and benchmark datasets."""

from app.evaluations.core.contracts import (
    BenchmarkCase,
    CaseEvaluationResult,
    DimensionEvaluationOutcome,
    EvaluationRunSummary,
    RegressionComparisonResult,
)
from app.evaluations.core.registry import EvaluatorRegistry, build_default_evaluator_registry
from app.evaluations.core.runner import EvaluationRunner
from app.evaluations.datasets.dataset_registry import EvaluationDatasetRegistry

__all__ = [
    "BenchmarkCase",
    "CaseEvaluationResult",
    "DimensionEvaluationOutcome",
    "EvaluationDatasetRegistry",
    "EvaluationRunSummary",
    "EvaluationRunner",
    "EvaluatorRegistry",
    "RegressionComparisonResult",
    "build_default_evaluator_registry",
]
