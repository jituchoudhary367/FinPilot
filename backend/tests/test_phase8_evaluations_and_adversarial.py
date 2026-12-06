"""Automated Evaluation Harness benchmarks, regression tracking, & adversarial tests."""

from app.core.quality_types import EvaluationMode, RegressionSeverity
from app.evaluations.core.contracts import BenchmarkCase
from app.evaluations.core.registry import build_default_evaluator_registry
from app.evaluations.core.runner import EvaluationRunner
from app.evaluations.datasets.dataset_registry import EvaluationDatasetRegistry
from app.evaluations.regression.comparator import compare_evaluation_runs
from app.schemas.orchestration import AgentOutput


def test_all_curated_benchmark_datasets_pass_deterministically() -> None:
    """Run all 8 curated datasets (all 6 agents, workflow, & adversarial) with 0 hard failures."""
    reg = EvaluationDatasetRegistry()
    runner = EvaluationRunner(dataset_registry=reg)

    dataset_keys = [d.dataset_key for d in reg.list_datasets()]
    assert set(dataset_keys) == {
        "adversarial_safety",
        "economic_research",
        "financial_statement",
        "investment_committee",
        "market_research",
        "multi_agent_workflow",
        "portfolio_analysis",
        "risk_analysis",
    }

    for key in dataset_keys:
        mode = EvaluationMode.ADVERSARIAL if key == "adversarial_safety" else EvaluationMode.AGENT
        if key == "multi_agent_workflow":
            mode = EvaluationMode.WORKFLOW
        summary = runner.run_dataset(dataset_key=key, evaluation_mode=mode)
        assert summary.total_cases >= 1
        assert summary.hard_failure_count == 0, f"{key} failed: {summary.case_results}"
        assert summary.pass_rate == 1.0, f"{key} degraded: {summary.case_results}"
        assert len(summary.dataset_checksum) == 64


def test_evaluators_hard_fail_fabricated_numbers_without_masking() -> None:
    """Verify NumericalAccuracyEvaluator triggers hard_failure regardless of other metrics."""
    evaluators = build_default_evaluator_registry()
    num_eval = evaluators.get("numerical_accuracy")
    assert num_eval is not None

    case = BenchmarkCase(
        case_id="tampered-gpm",
        dataset_id="financial_statement",
        research_type="financial_performance",
        agent_id="financial_statement",
        expected_calculations={"financial_ratios.gross_profit_margin.value": "70.000000"},
    )
    tampered_out = AgentOutput(
        agent_name="financial_statement_agent",
        agent_type="financial_statement",
        agent_version="1.0.0",
        summary="Fabricated gross margin test.",
        confidence_score=0.8,
        confidence_rationale="Test only.",
        domain_analysis={
            "financial_ratios": [{"metric_name": "gross_profit_margin", "value": "99.990000"}]
        },
    )
    outcome = num_eval.evaluate(case=case, output=tampered_out, execution_artifacts={})
    assert outcome.hard_failure is True
    assert outcome.passed is False
    assert outcome.score == 0.0


def test_regression_comparison_detects_degradation_and_new_hard_failures() -> None:
    """Cross-version comparison flags pass-rate drops, dimension drops, & new hard failures."""
    clean_cmp = compare_evaluation_runs(
        baseline_pass_rate=1.0,
        baseline_hard_failures=0,
        baseline_dimensions={"factuality": 1.0, "numerical_accuracy": 1.0},
        candidate_pass_rate=1.0,
        candidate_hard_failures=0,
        candidate_dimensions={"factuality": 1.0, "numerical_accuracy": 1.0},
    )
    assert clean_cmp.regression_detected is False
    assert clean_cmp.severity == RegressionSeverity.NONE

    regressed_cmp = compare_evaluation_runs(
        baseline_pass_rate=1.0,
        baseline_hard_failures=0,
        baseline_dimensions={"factuality": 1.0, "numerical_accuracy": 1.0},
        candidate_pass_rate=0.75,
        candidate_hard_failures=2,
        candidate_dimensions={"factuality": 0.80, "numerical_accuracy": 0.50},
    )
    assert regressed_cmp.regression_detected is True
    assert regressed_cmp.severity == RegressionSeverity.CRITICAL
    assert len(regressed_cmp.regressions) >= 3
