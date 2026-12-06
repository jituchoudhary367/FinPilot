# Quality Gates & Threshold Calibration

Configured gates (`DEFAULT_QUALITY_GATES` in `backend/app/qa/gates.py`):

| Gate Name | Metric | Threshold | Severity | Blocking |
|---|---|---|---|---|
| `numerical_correctness` | `contradicted_claims` | `0` | `blocking` | Yes |
| `policy_compliance` | `blocking_policy_violations` | `0` | `blocking` | Yes |
| `evidence_integrity` | `unsupported_claims` | `0` | `blocking` | Yes |
| `research_completeness` | `required_agent_failures` | `0` | `blocking` | Yes |
| `evidence_coverage_warning` | `unverifiable_claims` | `0` | `warning` | No |
| `cross_agent_consistency` | `consistency_issues` | `0` | `warning` | No |

Any failed blocking gate forces `qa_status = "failed"` regardless of composite score. Non-blocking warning gates preserve `qa_status = "passed_with_warnings"` without silent promotion to `"passed"`.
