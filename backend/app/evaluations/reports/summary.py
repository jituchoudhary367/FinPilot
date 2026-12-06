"""Structured evaluation summary formatting helpers."""

from typing import Any

from app.evaluations.core.contracts import EvaluationRunSummary


def build_evaluation_report_dict(summary: EvaluationRunSummary) -> dict[str, Any]:
    """Serialize reproducible metadata, per-dimension metrics, and failures."""
    return {
        "dataset_key": summary.dataset_key,
        "dataset_version": summary.dataset_version,
        "dataset_checksum": summary.dataset_checksum,
        "evaluation_mode": str(summary.evaluation_mode),
        "agent_version": summary.agent_version,
        "prompt_version": summary.prompt_version,
        "guardrail_policy_version": summary.guardrail_policy_version,
        "evaluation_code_version": summary.evaluation_code_version,
        "total_cases": summary.total_cases,
        "passed_cases": summary.passed_cases,
        "failed_cases": summary.failed_cases,
        "hard_failure_count": summary.hard_failure_count,
        "pass_rate": summary.pass_rate,
        "dimension_averages": summary.dimension_averages,
    }
