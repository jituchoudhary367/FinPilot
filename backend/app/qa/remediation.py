"""Controlled failure handling and bounded QA remediation decision matrix."""

from dataclasses import dataclass

from app.core.quality_types import QAStatus
from app.qa.contracts import ResearchQAEvaluation

MAX_QA_RERUNS = 3


@dataclass(frozen=True, slots=True)
class RemediationDecision:
    """Explicit bounded action recommended for a QA evaluation result."""

    action: str  # none | warn_and_flag | block_and_reject | bounded_reverify
    should_block_output: bool
    can_rerun: bool
    reason: str


def determine_remediation_action(
    evaluation: ResearchQAEvaluation,
    *,
    current_qa_version: int = 1,
) -> RemediationDecision:
    """Map ResearchQA findings to controlled, bounded remediation without infinite loops."""
    if evaluation.qa_status == QAStatus.FAILED:
        can_rerun = current_qa_version < MAX_QA_RERUNS
        return RemediationDecision(
            action="block_and_reject",
            should_block_output=True,
            can_rerun=can_rerun,
            reason=(
                f"Blocking QA gates failed ({len(evaluation.hard_failures)} hard failure(s)); "
                "output must not be presented as quality-validated research."
            ),
        )
    if evaluation.qa_status in (QAStatus.PASSED_WITH_WARNINGS, QAStatus.NEEDS_REVIEW):
        return RemediationDecision(
            action="warn_and_flag",
            should_block_output=False,
            can_rerun=current_qa_version < MAX_QA_RERUNS,
            reason=(
                f"QA passed with {len(evaluation.warnings)} warning(s) and "
                f"{evaluation.unverifiable_claims} unverifiable claim(s); warnings kept visible."
            ),
        )
    return RemediationDecision(
        action="none",
        should_block_output=False,
        can_rerun=False,
        reason="All configured QA quality gates passed.",
    )
