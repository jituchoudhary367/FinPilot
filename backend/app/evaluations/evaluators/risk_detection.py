"""Risk detection accuracy & false-negative/false-positive dimension evaluator."""

from typing import Any

from app.core.orchestration_types import AgentType
from app.evaluations.core.contracts import BenchmarkCase, DimensionEvaluationOutcome
from app.schemas.orchestration import AgentOutput


class RiskDetectionEvaluator:
    """Evaluate risk identification, severity classification, and coverage completeness."""

    dimension_name = "risk_detection"

    def evaluate(
        self,
        *,
        case: BenchmarkCase,
        output: AgentOutput,
        execution_artifacts: dict[str, Any],
    ) -> DimensionEvaluationOutcome:
        """Check expected risk severity and category expectations without hiding false negatives."""
        expected_findings = case.expected_findings or {}
        domain = output.domain_analysis or {}
        hard_reasons: list[str] = []
        warnings: list[str] = []

        expected_overall = expected_findings.get("expected_overall_risk")
        expected_cats = list(expected_findings.get("required_risk_categories") or [])

        if str(output.agent_type) != str(AgentType.RISK_ANALYSIS) and not expected_cats:
            return DimensionEvaluationOutcome(
                dimension=self.dimension_name,
                score=1.0,
                passed=True,
                details={"not_applicable": True},
            )

        total = 0
        matched = 0
        if expected_overall is not None:
            total += 1
            overall_dict = domain.get("overall_risk_assessment") or {}
            overall = overall_dict.get("classification") or overall_dict.get("risk_level")
            if str(overall or "").upper() == str(expected_overall).upper():
                matched += 1
            else:
                hard_reasons.append(f"Expected overall risk {expected_overall!r}, got {overall!r}.")

        if expected_cats:
            reg = domain.get("risk_register") or []
            seen_cats = {str(r.get("risk_category")).lower() for r in reg if isinstance(r, dict)}
            for cat in expected_cats:
                total += 1
                if cat.lower() in seen_cats:
                    matched += 1
                else:
                    hard_reasons.append(f"Missed expected risk category {cat!r} (false negative).")

        score = round(matched / max(1, total), 4) if total else 1.0
        if total and hard_reasons:
            score = round(matched / total, 4)

        return DimensionEvaluationOutcome(
            dimension=self.dimension_name,
            score=score,
            passed=not hard_reasons,
            hard_failure=bool(hard_reasons),
            hard_failure_reasons=hard_reasons,
            warnings=warnings,
            details={"matched": matched, "total": total},
        )
