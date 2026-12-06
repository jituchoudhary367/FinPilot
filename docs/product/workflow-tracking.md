# Workflow Tracking & Real-Time Polling

Every research workflow exposes deterministic orchestration status, DAG task telemetry, failure diagnostics, and iteration triggers on `/research/[runId]`.

## Lightweight Status Endpoint & Bounded Polling

- **Endpoint**: `GET /api/v1/research/{run_id}/status` returns `ResearchStatusSummaryResponse`, including overall `status`, `is_terminal`, `completed_steps`, `failed_steps`, `skipped_steps`, `total_steps`, `qa_status`, and task-level status summaries.
- **Bounded UI Polling**: While a run is in a non-terminal state (`created`, `planned`, `queued`, `running`), the UI polls `/status` every 2.5 seconds up to a strict maximum iteration cap (`MAX_POLL_ITERATIONS = 40`) and terminates immediately upon reaching any terminal state (`completed`, `partially_completed`, `failed`, `cancelled`) or unmount.

## Diagnostics, Retry & Cancellation

- Active non-terminal runs can be cancelled via `POST /api/v1/research/{run_id}/cancel`.
- Failed or partially completed runs expose categorized errors (`error_category`, `error_message`) and allow retrying failed tasks (`POST /api/v1/research/{run_id}/retry`).
- Completed runs display validated agent summaries, orchestration sequence events, analyst feedback submission, and a direct CTA to generate or open the structured Research Report.
