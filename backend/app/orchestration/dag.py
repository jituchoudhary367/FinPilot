"""Dynamic DAG validation, cycle detection, topological batching, and readiness resolution."""

from collections import defaultdict, deque

from app.core.orchestration_types import AgentExecutionStatus, DependencyType
from app.schemas.orchestration import PlannedDependencyEdge, PlannedTaskNode

_HARD_FAILURE_STATUSES: frozenset[AgentExecutionStatus] = frozenset(
    {
        AgentExecutionStatus.FAILED,
        AgentExecutionStatus.TIMED_OUT,
        AgentExecutionStatus.BLOCKED,
        AgentExecutionStatus.CANCELLED,
    }
)

_SUCCESS_STATUSES: frozenset[AgentExecutionStatus] = frozenset(
    {
        AgentExecutionStatus.SUCCEEDED,
        AgentExecutionStatus.SUCCEEDED_WITH_WARNINGS,
    }
)

_TERMINAL_STATUSES: frozenset[AgentExecutionStatus] = (
    _SUCCESS_STATUSES | _HARD_FAILURE_STATUSES | {AgentExecutionStatus.SKIPPED}
)


class DAGValidationError(ValueError):
    """Raised when a workflow DAG contains cycles, self-loops, or dangling references."""


class WorkflowDAG:
    """Directed acyclic dependency graph coordinating parallel and sequential workflow tasks."""

    def __init__(
        self,
        nodes: list[PlannedTaskNode],
        edges: list[PlannedDependencyEdge],
    ) -> None:
        self.nodes: dict[str, PlannedTaskNode] = {}
        for node in nodes:
            if node.task_key in self.nodes:
                raise DAGValidationError(f"Duplicate task_key in DAG: {node.task_key!r}")
            self.nodes[node.task_key] = node

        self.edges: list[PlannedDependencyEdge] = list(edges)
        self.upstream_of: dict[str, list[PlannedDependencyEdge]] = defaultdict(list)
        self.downstream_of: dict[str, list[PlannedDependencyEdge]] = defaultdict(list)

        seen_pairs: set[tuple[str, str]] = set()
        for edge in edges:
            if edge.upstream_task_key not in self.nodes:
                raise DAGValidationError(
                    f"Edge references unknown upstream task {edge.upstream_task_key!r}"
                )
            if edge.downstream_task_key not in self.nodes:
                raise DAGValidationError(
                    f"Edge references unknown downstream task {edge.downstream_task_key!r}"
                )
            if edge.upstream_task_key == edge.downstream_task_key:
                raise DAGValidationError(
                    f"Self-dependency is not allowed on task {edge.upstream_task_key!r}"
                )
            pair = (edge.upstream_task_key, edge.downstream_task_key)
            if pair in seen_pairs:
                raise DAGValidationError(f"Duplicate DAG edge {pair[0]!r} -> {pair[1]!r}")
            seen_pairs.add(pair)
            self.upstream_of[edge.downstream_task_key].append(edge)
            self.downstream_of[edge.upstream_task_key].append(edge)

        self._topological_order, self._batches = self._compute_order_and_batches()

    def _compute_order_and_batches(self) -> tuple[list[str], list[list[str]]]:
        in_degree: dict[str, int] = {key: len(self.upstream_of.get(key, [])) for key in self.nodes}
        queue: deque[str] = deque(
            sorted(
                (key for key, deg in in_degree.items() if deg == 0),
                key=lambda k: (self.nodes[k].priority, k),
            )
        )
        order: list[str] = []
        batches: list[list[str]] = []

        while queue:
            wave_size = len(queue)
            current_wave: list[str] = []
            next_candidates: list[str] = []
            for _ in range(wave_size):
                current = queue.popleft()
                current_wave.append(current)
                order.append(current)
                for edge in self.downstream_of.get(current, []):
                    target = edge.downstream_task_key
                    in_degree[target] -= 1
                    if in_degree[target] == 0:
                        next_candidates.append(target)
            batches.append(current_wave)
            for candidate in sorted(next_candidates, key=lambda k: (self.nodes[k].priority, k)):
                queue.append(candidate)

        if len(order) != len(self.nodes):
            cycle_nodes = sorted(set(self.nodes.keys()) - set(order))
            raise DAGValidationError(
                f"Workflow DAG contains a dependency cycle involving: {', '.join(cycle_nodes)}"
            )
        return order, batches

    @property
    def topological_order(self) -> list[str]:
        """Deterministic topological traversal order of all tasks."""
        return list(self._topological_order)

    @property
    def execution_batches(self) -> list[list[str]]:
        """Parallelizable dependency waves computed from topological depth."""
        return [list(batch) for batch in self._batches]

    def evaluate_pending_tasks(
        self,
        statuses: dict[str, AgentExecutionStatus],
    ) -> tuple[list[str], list[str]]:
        """Return `(ready_task_keys, newly_blocked_task_keys)` from current task states."""
        ready: list[str] = []
        blocked: list[str] = []

        for key in self._topological_order:
            status = statuses.get(key, AgentExecutionStatus.PENDING)
            if status not in (AgentExecutionStatus.PENDING, AgentExecutionStatus.QUEUED):
                continue

            incoming = self.upstream_of.get(key, [])
            is_blocked = False
            all_ready = True
            for edge in incoming:
                up_status = statuses.get(edge.upstream_task_key, AgentExecutionStatus.PENDING)
                if edge.dependency_type == DependencyType.REQUIRED:
                    if (
                        up_status in _HARD_FAILURE_STATUSES
                        or up_status == AgentExecutionStatus.SKIPPED
                    ):
                        is_blocked = True
                        break
                    if up_status not in _SUCCESS_STATUSES:
                        all_ready = False
                else:
                    # Optional dependencies must settle cleanly before downstream synthesis runs,
                    # unless skipped/failed cleanly without blocking downstream execution.
                    if up_status not in _TERMINAL_STATUSES:
                        all_ready = False

            if is_blocked:
                blocked.append(key)
            elif all_ready:
                ready.append(key)

        ready.sort(key=lambda k: (self.nodes[k].priority, k))
        return ready, blocked
