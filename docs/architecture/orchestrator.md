# FinPilot Multi-Agent Orchestrator Architecture

## Execution Pipeline

1. **API / Service Entry (`POST /api/v1/research`)**:
   - Validates user JWT/session, CSRF, `X-Workspace-ID`, `Permission.RESEARCH_MANAGE`, and PostgreSQL RLS tenant context.
   - Verifies that any `target_company_id`, `target_portfolio_id`, `evidence_ids`, or `calculation_ids` belong strictly to the active workspace.
   - Enforces idempotency via `(workspace_id, idempotency_key)`.
   - Constructs an immutable `ResearchContext` snapshot with scrubbed parameters and bounded `ExecutionBudget`.
2. **Planning & Persistence (`WorkflowPlanner`)**:
   - Advances workflow state `created -> validating -> planning -> queued`.
   - Builds or validates the `WorkflowDAG` (`WorkflowPlan`), creating `WorkflowExecution`, `WorkflowTask`, and `WorkflowDependency` rows.
3. **Concurrent Wave Execution (`ExecutionManager` & `ExecutionScheduler`)**:
   - Evaluates DAG readiness via `WorkflowDAG.evaluate_pending_tasks`.
   - Schedules ready independent tasks in parallel batches bounded by workspace concurrency (`ORCHESTRATOR_WORKSPACE_CONCURRENCY`) and global concurrency (`ORCHESTRATOR_MAX_CONCURRENT_RUNS`), backed by `asyncio.Semaphore` and optional Redis counters.
   - Tracks attempt records in `agent_executions`, structured outputs in `agent_outputs`, LLM usage in `llm_execution_records`, append-only state events in `workflow_events`, and wave snapshots in `execution_checkpoints`.
4. **Result Validation & Finalization (`OutputCollector`)**:
   - Validates `AgentOutput` Pydantic schema, prevents duplicate task output records, and verifies referenced `evidence_id` / `calculation_id` ownership inside PostgreSQL.
   - Advances workflow state through `collecting_results -> validating_evidence -> [synthesizing] -> evaluating -> completed | partially_completed | failed`.

## Background Dispatch (Celery + Redis)

When `dispatch_to_celery=true`, `research_orchestration_service.create_research_run` enqueues `finpilot.orchestrator.execute_workflow` to the Redis-backed Celery worker service (`worker` container in `docker-compose.yml`).
