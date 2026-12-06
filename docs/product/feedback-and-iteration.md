# Analyst Feedback & Research Iteration

FinPilot closes the analytical loop by letting users capture structured quality feedback and launch traceable follow-up research iterations without mutating historical records or silently changing agent behavior.

## Auditable Feedback (`POST /api/v1/feedback`)

- Analysts can submit feedback from either `/research/[runId]` or `/reports/[reportId]` using `FeedbackFormCard`.
- Supported categories include `missing_research_area`, `evidence_gap`, `factual_error`, `calculation_mismatch`, `incorrect_risk_assessment`, `incomplete_report`, `unsupported_claim`, `clarity`, `policy_concern`, and `other`, paired with severity (`low`, `medium`, `high`, `critical`), optional `claim_id` / `report_id`, and detailed notes.
- Feedback is stored in `quality_feedback` under RLS (`GET /api/v1/research/{research_id}/feedback`) and queued for human review; it **never** alters agent prompts, policy thresholds, or verified baseline data automatically.

## Traceable Reruns (`POST /api/v1/research/{run_id}/rerun`)

- Triggering **Run Updated Iteration** clones/refines parameters cleanly while setting `parent_run_id` to the original `ResearchRun.id`.
- Both runs retain independent workflow traces, QA evaluations, and report version histories (`v1`, `v2`, ...).
