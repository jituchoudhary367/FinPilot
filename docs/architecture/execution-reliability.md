# Execution Reliability, Retries, Checkpoints, and Recovery

## Failure Classification & Retry Policy

`OrchestrationFailureCategory` classifies every agent or runtime failure:

- **Retryable (up to `max_retries` with backoff)**: `tool_execution_error`, `provider_unavailable`, `rate_limited`, `timeout`.
- **Non-Retryable (fail fast)**: `validation_error`, `authorization_error`, `internal_error`, `dependency_failed`, `resource_limit_exceeded`, `cancelled`.

## Dependency Propagation & Partial Completion

- **`required` dependency failure**: Downstream dependent tasks transition directly to `blocked` (`dependency_failed`); the workflow finalizes as `failed`.
- **`optional` dependency failure**: Downstream synthesis tasks remain runnable once the optional task settles; the workflow finalizes as `partially_completed` rather than aborting unnecessarily.

## Durable Checkpoints & Celery Idempotent Recovery

- After every execution wave and at finalization, `ExecutionManager` persists an append-only `ExecutionCheckpoint` row recording `completed_task_keys`, `failed_task_keys`, `skipped_task_keys`, `pending_task_keys`, and `workflow_status`.
- `app/workers/celery_app.py` configures `task_acks_late=True`, `task_reject_on_worker_lost=True`, and `worker_prefetch_multiplier=1`.
- `execute_workflow_async` is idempotent:
  - Terminal workflow executions (`completed`, `partially_completed`, `failed`, `cancelled`, `rejected`, `approved`) return `idempotent_noop=True` on duplicate task delivery.
  - In-flight `running` tasks stranded by a worker crash are safely reset to `queued` with a `worker.recovered_stale_task` event before resuming unfinished waves, without duplicating already-succeeded `AgentOutputRecord` entries.
