"""Workspace-scoped operational cost, token usage, and resource quota controls."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppException
from app.core.orchestration_types import TERMINAL_WORKFLOW_STATUSES
from app.models.mcp_execution import MCPExecution
from app.models.orchestration import LLMExecutionRecord, ResearchRun
from app.models.reports import ReportExportRecord


async def get_workspace_usage_summary(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    settings: Settings,
) -> dict[str, Any]:
    """Aggregate workspace token, MCP call, export storage, & concurrency usage safely."""
    day_start = datetime.now(tz=UTC) - timedelta(hours=24)

    tokens_today = int(
        (
            await db.scalar(
                select(func.coalesce(func.sum(LLMExecutionRecord.total_tokens), 0)).where(
                    LLMExecutionRecord.workspace_id == workspace_id,
                    LLMExecutionRecord.created_at >= day_start,
                )
            )
        )
        or 0
    )

    tokens_total = int(
        (
            await db.scalar(
                select(func.coalesce(func.sum(LLMExecutionRecord.total_tokens), 0)).where(
                    LLMExecutionRecord.workspace_id == workspace_id
                )
            )
        )
        or 0
    )

    mcp_calls_today = int(
        (
            await db.scalar(
                select(func.count(MCPExecution.id)).where(
                    MCPExecution.workspace_id == workspace_id,
                    MCPExecution.requested_at >= day_start,
                )
            )
        )
        or 0
    )

    export_bytes_total = int(
        (
            await db.scalar(
                select(func.coalesce(func.sum(ReportExportRecord.byte_size), 0)).where(
                    ReportExportRecord.workspace_id == workspace_id
                )
            )
        )
        or 0
    )

    terminal_statuses = tuple(str(s) for s in TERMINAL_WORKFLOW_STATUSES)
    active_runs = int(
        (
            await db.scalar(
                select(func.count(ResearchRun.id)).where(
                    ResearchRun.workspace_id == workspace_id,
                    ResearchRun.status.notin_(terminal_statuses),
                )
            )
        )
        or 0
    )

    budget = settings.WORKSPACE_DAILY_TOKEN_BUDGET
    utilization = round((tokens_today / budget) * 100.0, 2) if budget > 0 else 0.0

    return {
        "workspace_id": str(workspace_id),
        "window_hours": 24,
        "tokens_used_24h": tokens_today,
        "tokens_used_total": tokens_total,
        "daily_token_budget": budget,
        "budget_utilization_pct": utilization,
        "mcp_calls_24h": mcp_calls_today,
        "export_storage_bytes": export_bytes_total,
        "active_research_runs": active_runs,
        "workspace_concurrency_limit": settings.ORCHESTRATOR_WORKSPACE_CONCURRENCY,
        "attribution_note": (
            "Usage counts reflect recorded internal token, MCP execution, and export metrics; "
            "external provider billing invoices are not estimated here."
        ),
    }


async def enforce_workspace_token_budget(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    settings: Settings,
) -> None:
    """Reject new LLM-enabled workflows explicitly when daily workspace token budget is reached."""
    if not settings.LLM_ENABLED:
        return
    day_start = datetime.now(tz=UTC) - timedelta(hours=24)
    tokens_today = int(
        (
            await db.scalar(
                select(func.coalesce(func.sum(LLMExecutionRecord.total_tokens), 0)).where(
                    LLMExecutionRecord.workspace_id == workspace_id,
                    LLMExecutionRecord.created_at >= day_start,
                )
            )
        )
        or 0
    )
    if tokens_today >= settings.WORKSPACE_DAILY_TOKEN_BUDGET:
        raise AppException(
            "Workspace daily LLM token budget exceeded. Research execution was paused explicitly "
            "rather than silently truncated.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="workspace_token_budget_exceeded",
        )
