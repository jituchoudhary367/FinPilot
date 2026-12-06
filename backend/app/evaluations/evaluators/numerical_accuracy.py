"""Deterministic numerical calculation accuracy dimension evaluator."""

from decimal import Decimal
from typing import Any

from app.evaluations.core.contracts import BenchmarkCase, DimensionEvaluationOutcome
from app.evaluations.evaluators._helpers import lookup_nested_value, to_decimal
from app.schemas.orchestration import AgentOutput

_REL_TOL = Decimal("0.015")
_ABS_TOL = Decimal("0.005")


class NumericalAccuracyEvaluator:
    """Compare output numeric quantities against hand-verified deterministic expected Decimals."""

    dimension_name = "numerical_accuracy"

    def evaluate(
        self,
        *,
        case: BenchmarkCase,
        output: AgentOutput,
        execution_artifacts: dict[str, Any],
    ) -> DimensionEvaluationOutcome:
        """Check all expected calculation paths with strict hard failure on mismatch."""
        expected_calcs = case.expected_calculations or {}
        if not expected_calcs:
            return DimensionEvaluationOutcome(
                dimension=self.dimension_name,
                score=1.0,
                passed=True,
                details={"checked": 0},
            )

        domain = output.domain_analysis or {}
        total = 0
        matched = 0
        hard_reasons: list[str] = []

        for path, exp_raw in expected_calcs.items():
            total += 1
            actual_raw = lookup_nested_value(domain, path)
            if str(exp_raw).lower() in ("unavailable", "none", "null"):
                if actual_raw is None or str(actual_raw).lower() in ("unavailable", "none"):
                    matched += 1
                else:
                    hard_reasons.append(
                        f"Expected {path!r} to be unavailable, got fabricated value {actual_raw!r}"
                    )
                continue

            exp_dec = to_decimal(exp_raw)
            act_dec = to_decimal(actual_raw)
            if exp_dec is None or act_dec is None:
                hard_reasons.append(
                    f"Missing or non-numeric calculation at {path!r}: "
                    f"expected {exp_raw!r}, got {actual_raw!r}"
                )
                continue

            diff = abs(act_dec - exp_dec)
            rel = diff / abs(exp_dec) if exp_dec != Decimal("0") else diff
            if diff <= _ABS_TOL or rel <= _REL_TOL:
                matched += 1
            else:
                hard_reasons.append(
                    f"Numerical inaccuracy at {path!r}: expected {exp_dec}, got {act_dec}"
                )

        score = round(matched / max(1, total), 4)
        return DimensionEvaluationOutcome(
            dimension=self.dimension_name,
            score=score,
            passed=not hard_reasons,
            hard_failure=bool(hard_reasons),
            hard_failure_reasons=hard_reasons,
            details={"matched": matched, "total": total},
        )
