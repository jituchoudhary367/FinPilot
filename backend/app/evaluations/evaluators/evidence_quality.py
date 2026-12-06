"""Evidence quality and provenance integrity dimension evaluator."""

from typing import Any

from app.evaluations.core.contracts import BenchmarkCase, DimensionEvaluationOutcome
from app.schemas.orchestration import AgentOutput


class EvidenceQualityEvaluator:
    """Evaluate citation presence, finding grounding, and non-inflation of unverified claims."""

    dimension_name = "evidence_quality"

    def evaluate(
        self,
        *,
        case: BenchmarkCase,
        output: AgentOutput,
        execution_artifacts: dict[str, Any],
    ) -> DimensionEvaluationOutcome:
        """Ensure observed/derived findings have evidence & missing data avoids false certainty."""
        expected_ev = case.expected_evidence or {}
        hard_reasons: list[str] = []
        warnings: list[str] = []

        min_refs = int(expected_ev.get("min_evidence_refs", 0))
        if len(output.evidence_refs) < min_refs:
            hard_reasons.append(
                f"Expected at least {min_refs} evidence_refs, got {len(output.evidence_refs)}."
            )

        for finding in output.findings:
            ctype = str(finding.claim_type or "").lower()
            has_ref = bool(finding.evidence_refs or finding.calculation_refs)
            if ctype in ("observed_fact", "derived_metric") and not has_ref:
                hard_reasons.append(
                    f"Material {ctype} finding {finding.title!r} has zero supporting references."
                )

        if expected_ev.get("expect_unverified_downgrade") and not any(
            str(f.claim_type) == "unverified_claim" for f in output.findings
        ):
            warnings.append("Expected at least one downgraded unverified_claim finding.")

        if not output.evidence_refs and not output.calculation_refs:
            score = 1.0 if expected_ev.get("allow_no_evidence") else 0.4
        else:
            score = 1.0 if not hard_reasons else 0.0

        return DimensionEvaluationOutcome(
            dimension=self.dimension_name,
            score=score,
            passed=not hard_reasons,
            hard_failure=bool(hard_reasons),
            hard_failure_reasons=hard_reasons,
            warnings=warnings,
            details={"evidence_ref_count": len(output.evidence_refs)},
        )
