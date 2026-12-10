"""Low-cardinality Prometheus / OpenMetrics operational telemetry for FinPilot."""

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)

FINPILOT_REGISTRY = CollectorRegistry(auto_describe=True)

HTTP_REQUESTS_TOTAL = Counter(
    "finpilot_http_requests_total",
    "Total HTTP requests served by FinPilot API",
    labelnames=["method", "path", "status_code"],
    registry=FINPILOT_REGISTRY,
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "finpilot_http_request_duration_seconds",
    "HTTP request duration in seconds",
    labelnames=["method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 15.0),
    registry=FINPILOT_REGISTRY,
)

RESEARCH_WORKFLOWS_TOTAL = Counter(
    "finpilot_research_workflows_total",
    "Research workflow terminal outcomes",
    labelnames=["research_category", "status"],
    registry=FINPILOT_REGISTRY,
)

AGENT_EXECUTIONS_TOTAL = Counter(
    "finpilot_agent_executions_total",
    "Domain agent executions by agent_type and status",
    labelnames=["agent_type", "status"],
    registry=FINPILOT_REGISTRY,
)

AGENT_EXECUTION_DURATION_SECONDS = Histogram(
    "finpilot_agent_execution_duration_seconds",
    "Agent execution latency in seconds",
    labelnames=["agent_type"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 15.0, 30.0, 60.0),
    registry=FINPILOT_REGISTRY,
)

LLM_TOKENS_TOTAL = Counter(
    "finpilot_llm_tokens_total",
    "LLM tokens consumed across provider executions",
    labelnames=["provider", "model", "token_type"],
    registry=FINPILOT_REGISTRY,
)

MCP_TOOL_CALLS_TOTAL = Counter(
    "finpilot_mcp_tool_calls_total",
    "Centralized MCP Gateway tool invocations",
    labelnames=["provider_code", "status"],
    registry=FINPILOT_REGISTRY,
)

QA_EVALUATIONS_TOTAL = Counter(
    "finpilot_qa_evaluations_total",
    "Research QA evaluations by terminal QA status",
    labelnames=["qa_status"],
    registry=FINPILOT_REGISTRY,
)

REPORT_EXPORTS_TOTAL = Counter(
    "finpilot_report_exports_total",
    "Research report exports by format and status",
    labelnames=["export_format", "status"],
    registry=FINPILOT_REGISTRY,
)

RATE_LIMIT_REJECTIONS_TOTAL = Counter(
    "finpilot_rate_limit_rejections_total",
    "HTTP 429 rate-limit rejections by limiter scope",
    labelnames=["scope"],
    registry=FINPILOT_REGISTRY,
)


def render_prometheus_metrics() -> tuple[bytes, str]:
    """Serialize all low-cardinality FinPilot metrics into OpenMetrics exposition format."""
    return generate_latest(FINPILOT_REGISTRY), CONTENT_TYPE_LATEST
