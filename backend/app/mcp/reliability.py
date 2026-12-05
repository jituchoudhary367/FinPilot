"""Reliability primitives for the MCP Gateway: circuit breaker, rate limiter, bounded retries."""

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.mcp_types import MCPCircuitState, MCPServerStatus
from app.core.rate_limit import InMemoryRateLimiter
from app.models.mcp_server import MCPServer

logger = logging.getLogger(__name__)

_FALLBACK_RATE_LIMITER = InMemoryRateLimiter()


class MCPRateLimitExceededError(Exception):
    """Raised when a workspace/provider/server rate ceiling is exceeded."""


class MCPCircuitOpenError(Exception):
    """Raised when an MCP server circuit breaker is OPEN and recovery window has not elapsed."""


class MCPTransientExecutionError(Exception):
    """Raised on transient timeout/transport errors eligible for bounded retry."""

    def __init__(self, message: str, *, retry_count: int = 0) -> None:
        super().__init__(message)
        self.retry_count = retry_count


class MCPTimeoutExecutionError(MCPTransientExecutionError):
    """Raised when an MCP call exceeds configured timeout budgets."""


async def check_mcp_rate_limit(
    redis_client: Redis | None,
    *,
    workspace_id: UUID,
    server_id: UUID,
    provider_code: str,
    limit_per_minute: int,
) -> None:
    """Enforce per-workspace, per-server/provider fixed-window minute rate limiting."""
    key = f"finpilot:mcp:ratelimit:{workspace_id}:{provider_code.upper()}:{server_id}"
    count: int | None = None
    if redis_client is not None:
        try:
            async with redis_client.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, 60, nx=True)
                results = await pipe.execute()
            count = int(results[0])
        except RedisError as exc:
            logger.warning(
                "Redis unavailable for MCP rate limiter; using in-memory fallback",
                extra={"error": str(exc)},
            )
            count = None

    if count is None:
        count = _FALLBACK_RATE_LIMITER.increment(key, 60)

    if count > limit_per_minute:
        raise MCPRateLimitExceededError(
            f"MCP rate limit exceeded for server {server_id} ({limit_per_minute}/min)"
        )


def evaluate_circuit_before_call(
    server: MCPServer,
    *,
    recovery_seconds: float,
    now: datetime | None = None,
) -> None:
    """Check and optionally transition an OPEN circuit to HALF_OPEN when cooldown elapses."""
    current_time = now or datetime.now(tz=UTC)
    if server.circuit_state == MCPCircuitState.OPEN.value:
        opened_at = server.circuit_opened_at
        if opened_at is not None and current_time < opened_at + timedelta(seconds=recovery_seconds):
            raise MCPCircuitOpenError(f"Circuit breaker is OPEN for server '{server.name}'")
        # Transition to HALF_OPEN for a single recovery probe
        server.circuit_state = MCPCircuitState.HALF_OPEN.value
        server.updated_at = current_time


def record_circuit_success(server: MCPServer, *, now: datetime | None = None) -> None:
    """Reset failure tracking and close circuit breaker after a healthy execution."""
    current_time = now or datetime.now(tz=UTC)
    server.circuit_state = MCPCircuitState.CLOSED.value
    server.failure_count = 0
    server.circuit_opened_at = None
    server.last_error = None
    server.health_status = "healthy"
    if server.status in {MCPServerStatus.DEGRADED.value, MCPServerStatus.ERROR.value}:
        server.status = MCPServerStatus.CONNECTED.value
    server.updated_at = current_time


def record_circuit_failure(
    server: MCPServer,
    *,
    failure_threshold: int,
    error_message: str,
    now: datetime | None = None,
) -> None:
    """Increment failure count and trip circuit breaker if threshold is reached."""
    current_time = now or datetime.now(tz=UTC)
    server.failure_count = int(server.failure_count or 0) + 1
    server.last_error = error_message[:500]
    server.updated_at = current_time

    if (
        server.circuit_state == MCPCircuitState.HALF_OPEN.value
        or server.failure_count >= failure_threshold
    ):
        server.circuit_state = MCPCircuitState.OPEN.value
        server.circuit_opened_at = current_time
        server.health_status = "unhealthy"
        server.status = MCPServerStatus.DEGRADED.value
    else:
        server.health_status = "degraded"


async def execute_with_retries[T](
    operation: Callable[[], Awaitable[T]],
    *,
    max_retries: int,
    request_deadline_seconds: float,
    base_delay_seconds: float = 0.05,
    max_delay_seconds: float = 1.0,
) -> tuple[T, int]:
    """Run an async MCP operation with bounded exponential backoff + jitter on transient errors."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + request_deadline_seconds
    retries_used = 0

    while True:
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise MCPTimeoutExecutionError(
                "MCP overall request deadline exceeded", retry_count=retries_used
            )
        try:
            result = await asyncio.wait_for(operation(), timeout=remaining)
            return result, retries_used
        except TimeoutError as exc:
            last_exc: MCPTransientExecutionError = MCPTimeoutExecutionError(
                "MCP tool execution timed out", retry_count=retries_used
            )
            last_exc.__cause__ = exc
        except MCPTransientExecutionError as exc:
            last_exc = exc
            last_exc.retry_count = retries_used

        if retries_used >= max_retries:
            last_exc.retry_count = retries_used
            raise last_exc

        retries_used += 1
        backoff = min(max_delay_seconds, base_delay_seconds * (2 ** (retries_used - 1)))
        jitter = random.uniform(0.0, backoff * 0.35)  # noqa: S311
        sleep_time = min(backoff + jitter, max(0.0, deadline - loop.time() - 0.01))
        if sleep_time <= 0:
            raise MCPTimeoutExecutionError(
                "MCP request deadline exhausted before retry", retry_count=retries_used
            )
        await asyncio.sleep(sleep_time)
