"""Async-safe observability context propagation (W3C trace_id, request_id, tenant/run IDs)."""

import re
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any
from uuid import uuid4

trace_id_var: ContextVar[str | None] = ContextVar("finpilot_trace_id", default=None)
request_id_var: ContextVar[str | None] = ContextVar("finpilot_request_id", default=None)
workspace_id_var: ContextVar[str | None] = ContextVar("finpilot_workspace_id", default=None)
research_id_var: ContextVar[str | None] = ContextVar("finpilot_research_id", default=None)
workflow_id_var: ContextVar[str | None] = ContextVar("finpilot_workflow_id", default=None)
execution_id_var: ContextVar[str | None] = ContextVar("finpilot_execution_id", default=None)
agent_id_var: ContextVar[str | None] = ContextVar("finpilot_agent_id", default=None)

_TRACEPARENT_RE = re.compile(r"^00-([0-9a-f]{32})-[0-9a-f]{16}-[0-9a-f]{2}$")


def resolve_or_create_trace_id(
    *, traceparent_header: str | None = None, trace_id_header: str | None = None
) -> str:
    """Extract a valid 32-hex W3C trace ID from incoming headers or generate a new one."""
    if traceparent_header:
        match = _TRACEPARENT_RE.match(traceparent_header.strip().lower())
        if match and match.group(1) != "0" * 32:
            return match.group(1)
    if trace_id_header:
        cleaned = trace_id_header.strip().lower().replace("-", "")
        if len(cleaned) == 32 and all(ch in "0123456789abcdef" for ch in cleaned):
            return cleaned
    return uuid4().hex


def format_traceparent(trace_id: str) -> str:
    """Format a valid W3C traceparent header value for cross-service propagation."""
    span_id = uuid4().hex[:16]
    return f"00-{trace_id}-{span_id}-01"


@contextmanager
def bind_observability_context(**fields: Any):
    """Bind request/workflow correlation IDs safely within an async execution block."""
    mapping = {
        "trace_id": trace_id_var,
        "request_id": request_id_var,
        "workspace_id": workspace_id_var,
        "research_id": research_id_var,
        "workflow_id": workflow_id_var,
        "execution_id": execution_id_var,
        "agent_id": agent_id_var,
    }
    tokens = []
    try:
        for key, value in fields.items():
            var = mapping.get(key)
            if var is not None and value is not None:
                tokens.append((var, var.set(str(value))))
        yield
    finally:
        for var, tok in reversed(tokens):
            var.reset(tok)


def current_observability_fields() -> dict[str, str]:
    """Return all currently bound non-empty trace/correlation fields."""
    fields: dict[str, str] = {}
    for name, var in (
        ("trace_id", trace_id_var),
        ("request_id", request_id_var),
        ("workspace_id", workspace_id_var),
        ("research_id", research_id_var),
        ("workflow_id", workflow_id_var),
        ("execution_id", execution_id_var),
        ("agent_id", agent_id_var),
    ):
        val = var.get()
        if val is not None:
            fields[name] = val
    return fields
