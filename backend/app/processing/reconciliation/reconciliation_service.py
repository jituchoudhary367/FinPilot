"""Reconciliation service persisting conflict evaluations for validated metrics."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.financial_metric import FinancialMetric
from app.models.reconciliation_record import ReconciliationRecord
from app.processing.reconciliation.conflict_detector import (
    RECONCILIATION_RULE_VERSION,
    evaluate_metric_conflict,
)
from app.schemas.processing import NormalizedFinancialObservation


async def reconcile_financial_metric(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    run_id: UUID,
    company_id: UUID,
    source_id: UUID,
    candidate: NormalizedFinancialObservation,
    candidate_metric_id: UUID | None,
) -> ReconciliationRecord | None:
    """Compare a canonical financial metric against existing workspace observations."""
    metric_code = (
        candidate.metric_mapping.canonical_metric_code if candidate.metric_mapping else None
    )
    if not metric_code or candidate.period_end is None:
        return None

    stmt = select(FinancialMetric).where(
        FinancialMetric.workspace_id == workspace_id,
        FinancialMetric.company_id == company_id,
        FinancialMetric.metric_code == metric_code,
    )
    existing = list((await db.scalars(stmt)).all())

    decision = evaluate_metric_conflict(
        candidate=candidate,
        candidate_source_id=source_id,
        candidate_metric_id=candidate_metric_id,
        existing_rows=existing,
    )

    period_key = (
        f"{candidate.reporting_period_type}:"
        f"{candidate.period_start.isoformat() if candidate.period_start else ''}.."
        f"{candidate.period_end.isoformat()}"
    )
    record = ReconciliationRecord(
        workspace_id=workspace_id,
        run_id=run_id,
        entity_type="financial_metric",
        subject_key=str(company_id),
        metric_code=metric_code,
        period_key=period_key,
        compared_observation_ids=decision.compared_observation_ids,
        selected_observation_id=decision.selected_observation_id,
        comparison_criteria=decision.comparison_criteria,
        conflict_status=decision.conflict_status.value,
        rationale=decision.rationale,
        rule_version=RECONCILIATION_RULE_VERSION,
        reconciled_at=datetime.now(tz=UTC),
        created_at=datetime.now(tz=UTC),
    )
    db.add(record)
    await db.flush()
    return record
