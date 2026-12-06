# Research Quality Assurance Lifecycle

`ResearchQAEngine` (`backend/app/qa/engine.py`) evaluates every workflow during the `EVALUATING` state before terminal workflow transition:

1. Verify task completion & required/optional workflow coverage.
2. Validate output schemas and run `GuardrailsEngine.check_output` per agent.
3. Run `ClaimVerificationEngine` Stages 1–4 across all persisted `AgentOutput` records.
4. Compute independent `dimension_scores` (`factuality`, `numerical_accuracy`, `evidence_quality`, `policy_compliance`, `completeness`, `consistency`).
5. Evaluate configured `QualityGateSpec` rules via `evaluate_quality_gates`.
6. Persist versioned `ResearchQAReport` (`qa_version = 1, 2, ...`), `QualityGateOutcome`, and `ClaimVerificationRecord` rows.
7. Emit `workflow.qa_evaluated`; transition run to `REJECTED` if any blocking QA gate fails.

Manual re-evaluation (`POST /api/v1/research/{research_id}/qa/run`) creates an incremented `qa_version` capped at `MAX_QA_RERUNS = 3` without overwriting prior reports. Passing QA confirms automated rule compliance under tested inputs — never universal factual truth or investment success.
