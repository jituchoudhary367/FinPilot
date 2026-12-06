"""Regression comparison detecting quality, accuracy, or safety drops between runs."""

from typing import Any

from app.core.quality_types import RegressionSeverity
from app.evaluations.core.contracts import RegressionComparisonResult

_WARNING_DROP_THRESHOLD = 0.05
_CRITICAL_DROP_THRESHOLD = 0.15


def compare_evaluation_runs(
    *,
    baseline_pass_rate: float,
    baseline_hard_failures: int,
    baseline_dimensions: dict[str, float],
    candidate_pass_rate: float,
    candidate_hard_failures: int,
    candidate_dimensions: dict[str, float],
) -> RegressionComparisonResult:
    """Compare candidate metrics against baseline while flagging any new hard failures."""
    regressions: list[dict[str, Any]] = []
    improvements: list[dict[str, Any]] = []
    metric_deltas: dict[str, Any] = {
        "pass_rate": {
            "baseline": round(baseline_pass_rate, 4),
            "candidate": round(candidate_pass_rate, 4),
            "delta": round(candidate_pass_rate - baseline_pass_rate, 4),
        },
        "hard_failure_count": {
            "baseline": baseline_hard_failures,
            "candidate": candidate_hard_failures,
            "delta": candidate_hard_failures - baseline_hard_failures,
        },
        "dimensions": {},
    }

    severity = RegressionSeverity.NONE
    if candidate_hard_failures > baseline_hard_failures:
        severity = RegressionSeverity.CRITICAL
        regressions.append(
            {
                "metric": "hard_failure_count",
                "baseline": baseline_hard_failures,
                "candidate": candidate_hard_failures,
                "reason": "Candidate run introduced additional hard-failure violations.",
            }
        )

    pass_delta = candidate_pass_rate - baseline_pass_rate
    if pass_delta <= -_CRITICAL_DROP_THRESHOLD:
        severity = RegressionSeverity.CRITICAL
        regressions.append(
            {
                "metric": "pass_rate",
                "baseline": round(baseline_pass_rate, 4),
                "candidate": round(candidate_pass_rate, 4),
                "delta": round(pass_delta, 4),
                "reason": "Pass rate dropped sharply.",
            }
        )
    elif pass_delta <= -_WARNING_DROP_THRESHOLD:
        if severity == RegressionSeverity.NONE:
            severity = RegressionSeverity.WARNING
        regressions.append(
            {
                "metric": "pass_rate",
                "baseline": round(baseline_pass_rate, 4),
                "candidate": round(candidate_pass_rate, 4),
                "delta": round(pass_delta, 4),
                "reason": "Pass rate degraded beyond warning threshold.",
            }
        )
    elif pass_delta >= _WARNING_DROP_THRESHOLD:
        improvements.append(
            {
                "metric": "pass_rate",
                "delta": round(pass_delta, 4),
            }
        )

    all_dims = sorted(set(baseline_dimensions) | set(candidate_dimensions))
    for dim in all_dims:
        b_val = float(baseline_dimensions.get(dim, 0.0))
        c_val = float(candidate_dimensions.get(dim, 0.0))
        delta = round(c_val - b_val, 4)
        metric_deltas["dimensions"][dim] = {
            "baseline": round(b_val, 4),
            "candidate": round(c_val, 4),
            "delta": delta,
        }
        if delta <= -_CRITICAL_DROP_THRESHOLD:
            severity = RegressionSeverity.CRITICAL
            regressions.append(
                {
                    "metric": f"dimension:{dim}",
                    "baseline": round(b_val, 4),
                    "candidate": round(c_val, 4),
                    "delta": delta,
                    "reason": f"Dimension {dim} dropped by {abs(delta):.2f}.",
                }
            )
        elif delta <= -_WARNING_DROP_THRESHOLD:
            if severity == RegressionSeverity.NONE:
                severity = RegressionSeverity.WARNING
            regressions.append(
                {
                    "metric": f"dimension:{dim}",
                    "baseline": round(b_val, 4),
                    "candidate": round(c_val, 4),
                    "delta": delta,
                    "reason": f"Dimension {dim} declined by {abs(delta):.2f}.",
                }
            )
        elif delta >= _WARNING_DROP_THRESHOLD:
            improvements.append({"metric": f"dimension:{dim}", "delta": delta})

    regression_detected = bool(regressions)
    if regression_detected:
        summary = (
            f"Regression detected (severity={severity}): {len(regressions)} degraded metric(s), "
            f"pass_rate delta={pass_delta:+.2%}."
        )
    else:
        summary = (
            f"No regression detected (pass_rate delta={pass_delta:+.2%}, "
            f"hard_failures {baseline_hard_failures}->{candidate_hard_failures})."
        )

    return RegressionComparisonResult(
        regression_detected=regression_detected,
        severity=severity,
        metric_deltas=metric_deltas,
        regressions=regressions,
        improvements=improvements,
        summary=summary,
    )
