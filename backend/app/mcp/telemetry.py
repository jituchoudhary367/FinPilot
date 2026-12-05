"""Observability metrics aggregation and OpenTelemetry-compatible span tracing helpers."""

import logging
import math
import time
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from app.core.mcp_types import MCPCacheStatus, MCPExecutionStatus
from app.mcp.adapters import list_provider_compatibility
from app.models.mcp_execution import MCPExecution
from app.schemas.mcp import MCPProviderTelemetry, MCPTelemetrySummaryResponse

logger = logging.getLogger(__name__)


@dataclass
class MCPTraceSpan:
    """Structured telemetry span captured for each MCP gateway invocation."""

    trace_id: str
    span_name: str
    attributes: dict[str, Any] = field(default_factory=dict)
    started_monotonic: float = field(default_factory=time.perf_counter)
    duration_ms: float = 0.0


class MCPTelemetryRegistry:
    """In-memory fast counters complementary to PostgreSQL execution telemetry."""

    def __init__(self) -> None:
        self._counters: dict[str, int] = defaultdict(int)

    def record_event(self, metric_name: str, amount: int = 1) -> None:
        self._counters[metric_name] += amount

    def snapshot(self) -> dict[str, int]:
        return dict(self._counters)

    @contextmanager
    def start_span(
        self, span_name: str, *, attributes: dict[str, Any] | None = None
    ) -> Iterator[MCPTraceSpan]:
        span = MCPTraceSpan(
            trace_id=uuid4().hex,
            span_name=span_name,
            attributes=dict(attributes or {}),
        )
        try:
            yield span
        finally:
            span.duration_ms = round((time.perf_counter() - span.started_monotonic) * 1000.0, 3)
            logger.info(
                "MCP telemetry span",
                extra={
                    "trace_id": span.trace_id,
                    "span_name": span.span_name,
                    "duration_ms": span.duration_ms,
                    **span.attributes,
                },
            )


def build_telemetry_summary(
    workspace_id: UUID, executions: list[MCPExecution]
) -> MCPTelemetrySummaryResponse:
    """Aggregate workspace MCP execution telemetry rows into structured KPIs."""
    total = len(executions)
    status_counts: dict[str, int] = defaultdict(int)
    cache_hits = 0
    cache_misses = 0
    fallback_count = 0
    durations: list[float] = []

    by_provider: dict[str, list[MCPExecution]] = defaultdict(list)

    for row in executions:
        status_counts[row.execution_status] += 1
        if row.cache_status == MCPCacheStatus.HIT.value:
            cache_hits += 1
        elif row.cache_status == MCPCacheStatus.MISS.value:
            cache_misses += 1
        if row.fallback_used:
            fallback_count += 1
        durations.append(float(row.duration_ms))
        by_provider[row.provider_code].append(row)

    avg_duration = round(sum(durations) / total, 3) if total else 0.0
    if durations:
        ordered = sorted(durations)
        idx = max(0, min(len(ordered) - 1, math.ceil(0.95 * len(ordered)) - 1))
        p95_duration = round(ordered[idx], 3)
    else:
        p95_duration = 0.0

    cache_total = cache_hits + cache_misses
    hit_ratio = round(cache_hits / cache_total, 4) if cache_total else 0.0

    provider_rows: list[MCPProviderTelemetry] = []
    for provider_code in sorted(by_provider.keys()):
        rows = by_provider[provider_code]
        p_total = len(rows)
        p_success = sum(1 for r in rows if r.execution_status == MCPExecutionStatus.SUCCESS.value)
        p_fail = p_total - p_success
        p_hits = sum(1 for r in rows if r.cache_status == MCPCacheStatus.HIT.value)
        p_misses = sum(1 for r in rows if r.cache_status == MCPCacheStatus.MISS.value)
        p_fallback = sum(1 for r in rows if r.fallback_used)
        p_avg = round(sum(float(r.duration_ms) for r in rows) / p_total, 3) if p_total else 0.0
        provider_rows.append(
            MCPProviderTelemetry(
                provider_code=provider_code,
                total_executions=p_total,
                success_count=p_success,
                failure_count=p_fail,
                cache_hits=p_hits,
                cache_misses=p_misses,
                fallback_count=p_fallback,
                avg_duration_ms=p_avg,
            )
        )

    return MCPTelemetrySummaryResponse(
        workspace_id=workspace_id,
        total_executions=total,
        success_count=status_counts[MCPExecutionStatus.SUCCESS.value],
        failed_count=status_counts[MCPExecutionStatus.FAILED.value],
        timeout_count=status_counts[MCPExecutionStatus.TIMEOUT.value],
        rate_limited_count=status_counts[MCPExecutionStatus.RATE_LIMITED.value],
        circuit_open_count=status_counts[MCPExecutionStatus.CIRCUIT_OPEN.value],
        validation_failed_count=status_counts[MCPExecutionStatus.VALIDATION_FAILED.value],
        unauthorized_count=status_counts[MCPExecutionStatus.UNAUTHORIZED.value],
        cache_hits=cache_hits,
        cache_misses=cache_misses,
        cache_hit_ratio=hit_ratio,
        fallback_count=fallback_count,
        avg_duration_ms=avg_duration,
        p95_duration_ms=p95_duration,
        providers=provider_rows,
        provider_matrix=list_provider_compatibility(),
    )
