# Automated Evaluation Harness

The evaluation harness (`backend/app/evaluations/core/runner.py`) executes real Phase 7 domain engines and `GuardrailsEngine` policies deterministically against versioned benchmark suites (`EVALUATION_HARNESS_VERSION = "2026.12.v1"`).

## Evaluation Modes

- `unit`, `agent`, `workflow`, `regression`, `adversarial`, `dataset_comparison`, `version_comparison`.

## Reproducibility & API

Each run records `dataset_key`, `dataset_version`, SHA-256 `dataset_checksum`, `agent_version`, `prompt_version`, `model_provider`, `model_version`, `guardrail_policy_version`, and `evaluation_code_version` inside PostgreSQL (`evaluation_runs` & `evaluation_case_results`).

Endpoints:
- `POST /api/v1/evaluations/runs`
- `GET /api/v1/evaluations/runs`
- `GET /api/v1/evaluations/runs/{run_id}`
- `GET /api/v1/evaluations/agents/{agent_id}`
