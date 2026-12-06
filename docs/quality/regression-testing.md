# Regression Tracking & Controlled Feedback

## Regression Comparison

`compare_evaluation_runs` (`backend/app/evaluations/regression/comparator.py`) compares a candidate run against a baseline run across:
- `hard_failure_count` delta (`>0` -> `CRITICAL` regression)
- `pass_rate` delta (`<= -0.05` -> `WARNING`, `<= -0.15` -> `CRITICAL`)
- Independent dimension averages (`factuality`, `numerical_accuracy`, `evidence_quality`, `reasoning_quality`, `risk_detection`, `completeness`, `consistency`, `policy_compliance`).

Endpoints: `POST /api/v1/evaluations/regressions/compare` and `GET /api/v1/evaluations/regressions`.

## Auditable Feedback

`POST /api/v1/quality/feedback` and `GET /api/v1/quality/feedback` record structured analyst signals (`incorrect_finding`, `missing_evidence`, `misleading_interpretation`, `incorrect_calculation`, `incomplete_research`, `false_risk_identification`, `incorrect_synthesis`). Feedback never automatically alters production prompts, models, or baseline ground truth.
