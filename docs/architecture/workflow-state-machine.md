# Workflow & Agent Execution State Machines

Both workflows and individual agent task executions enforce explicit state transition graphs in `app/orchestration/state_machine.py`. Illegal transitions raise `InvalidStateTransitionError`.

## Research Workflow States (16 States)

```
created -> validating -> planning -> queued -> running -> collecting_results -> validating_evidence
                                                                                  |-> synthesizing -> evaluating
                                                                                  |-----------------> evaluating
evaluating -> review_required | approved | rejected | completed | partially_completed | failed | cancelled
review_required -> approved | rejected | cancelled
approved -> completed
```

Cancellation (`-> cancelled`) is permitted from non-terminal states (`created`, `validating`, `planning`, `queued`, `running`, `collecting_results`, `validating_evidence`, `synthesizing`, `evaluating`, `review_required`). Terminal states (`completed`, `partially_completed`, `failed`, `cancelled`, `approved` -> `completed`, `rejected`) allow no invalid backward transitions.

## Agent Task Execution States (11 States)

```
pending -> queued | blocked | skipped | cancelled
queued -> running | blocked | skipped | cancelled | failed
running -> succeeded | succeeded_with_warnings | failed | retrying | timed_out | cancelled
timed_out -> retrying | failed | cancelled
retrying -> queued | running | failed | cancelled | timed_out
```

Terminal task states (`succeeded`, `succeeded_with_warnings`, `failed`, `blocked`, `skipped`, `cancelled`, `timed_out` once finalized) prevent silent overwrites. Every state change appends an immutable `WorkflowEvent` audit row.
