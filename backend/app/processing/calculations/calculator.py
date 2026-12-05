"""Deterministic calculation executor loading verified workspace observations."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.core.processing_types import CalculationStatus
from app.models.calculation_record import CalculationRecord
from app.models.company import Company
from app.models.data_lineage_link import DataLineageLink
from app.models.evidence import EvidenceRecord
from app.models.financial_metric import FinancialMetric
from app.models.market_data import MarketData
from app.models.security import Security
from app.processing.calculations.base import ObservationInput
from app.processing.calculations.calculation_registry import CALCULATION_REGISTRY
from app.schemas.processing import CalculationRequest
from app.services.audit import add_audit_event

_METRIC_CODE_TO_ROLE: dict[str, str] = {
    "REVENUE": "revenue",
    "GROSS_PROFIT": "gross_profit",
    "OPERATING_INCOME": "operating_income",
    "NET_INCOME": "net_income",
    "TOTAL_ASSETS": "total_assets",
    "CURRENT_ASSETS": "current_assets",
    "CURRENT_LIABILITIES": "current_liabilities",
    "SHAREHOLDERS_EQUITY": "shareholders_equity",
    "INVENTORY": "inventory",
    "PREPAID_EXPENSES": "prepaid_expenses",
    "TOTAL_DEBT": "total_debt",
    "OPERATING_CASH_FLOW": "operating_cash_flow",
    "CAPITAL_EXPENDITURE": "capital_expenditure",
    "EARNINGS_PER_SHARE": "earnings_per_share",
    "SHARES_OUTSTANDING": "shares_outstanding",
}


async def execute_calculation(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    payload: CalculationRequest,
    request_id: str | None = None,
) -> CalculationRecord:
    """Resolve verified inputs within workspace, run deterministic formula, persist lineage."""
    spec = CALCULATION_REGISTRY.get(payload.metric_name)
    if spec is None:
        raise AppException(
            f"Unsupported calculation metric: {payload.metric_name}",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="unsupported_calculation_metric",
        )

    if payload.company_id is not None:
        comp = await db.scalar(
            select(Company).where(
                Company.workspace_id == workspace_id,
                Company.id == payload.company_id,
            )
        )
        if comp is None:
            raise AppException(
                "Referenced company was not found in this workspace",
                status_code=status.HTTP_404_NOT_FOUND,
                code="company_not_found",
            )
    if payload.security_id is not None:
        sec = await db.scalar(
            select(Security).where(
                Security.workspace_id == workspace_id,
                Security.id == payload.security_id,
            )
        )
        if sec is None:
            raise AppException(
                "Referenced security was not found in this workspace",
                status_code=status.HTTP_404_NOT_FOUND,
                code="security_not_found",
            )

    all_ids = list({*payload.observation_ids, *payload.input_observation_map.values()})
    fm_rows = list(
        (
            await db.scalars(
                select(FinancialMetric).where(
                    FinancialMetric.workspace_id == workspace_id,
                    FinancialMetric.id.in_(all_ids),
                )
            )
        ).all()
    )
    md_rows = list(
        (
            await db.scalars(
                select(MarketData).where(
                    MarketData.workspace_id == workspace_id,
                    MarketData.id.in_(all_ids),
                )
            )
        ).all()
    )

    fm_by_id = {row.id: row for row in fm_rows}
    md_by_id = {row.id: row for row in md_rows}

    for obs_id in all_ids:
        if obs_id not in fm_by_id and obs_id not in md_by_id:
            raise AppException(
                f"Observation '{obs_id}' was not found in this workspace",
                status_code=status.HTTP_404_NOT_FOUND,
                code="calculation_input_not_found",
            )

    # Require verified evidence links where attached to enforce validated-only inputs
    ev_ids = [
        ev_id
        for ev_id in (
            [r.evidence_id for r in fm_rows if r.evidence_id]
            + [r.evidence_id for r in md_rows if r.evidence_id]
        )
    ]
    if ev_ids:
        unvalidated = await db.scalar(
            select(EvidenceRecord.id).where(
                EvidenceRecord.workspace_id == workspace_id,
                EvidenceRecord.id.in_(ev_ids),
                EvidenceRecord.validation_status != "validated",
            )
        )
        if unvalidated is not None:
            raise AppException(
                "Calculations may only consume observations backed by validated evidence",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="unvalidated_calculation_input",
            )

    resolved_inputs: dict[str, ObservationInput] = {}

    def _to_obs_input(role: str, obs_id: UUID) -> ObservationInput:
        if obs_id in fm_by_id:
            fm = fm_by_id[obs_id]
            # Never silently substitute TOTAL_LIABILITIES for total_debt
            if role == "total_debt" and fm.metric_code == "TOTAL_LIABILITIES":
                raise AppException(
                    "TOTAL_LIABILITIES cannot be substituted for TOTAL_DEBT",
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="invalid_debt_substitution",
                )
            return ObservationInput(
                observation_id=fm.id,
                role=role,
                metric_code=fm.metric_code,
                value=fm.value,
                unit=fm.unit,
                currency=fm.currency,
                reporting_period_type=fm.reporting_period_type,
                period_start=fm.period_start,
                period_end=fm.period_end,
            )
        md = md_by_id[obs_id]
        return ObservationInput(
            observation_id=md.id,
            role=role,
            metric_code="MARKET_CLOSE_PRICE",
            value=md.close_price,
            unit="currency",
            currency=md.currency,
            reporting_period_type=md.data_frequency,
            period_start=None,
            period_end=None,
            observation_timestamp=md.observation_timestamp,
        )

    for role, obs_id in payload.input_observation_map.items():
        resolved_inputs[role.strip().lower()] = _to_obs_input(role.strip().lower(), obs_id)

    for obs_id in payload.observation_ids:
        if obs_id in fm_by_id:
            fm = fm_by_id[obs_id]
            role = _METRIC_CODE_TO_ROLE.get(fm.metric_code, fm.metric_code.lower())
            if role not in resolved_inputs:
                resolved_inputs[role] = _to_obs_input(role, obs_id)
        elif obs_id in md_by_id and "market_price" not in resolved_inputs:
            resolved_inputs["market_price"] = _to_obs_input("market_price", obs_id)

    result_spec = spec.evaluator(resolved_inputs, payload.formula_variant)

    now = datetime.now(tz=UTC)
    input_values_snapshot = {
        role: {
            "observation_id": str(inp.observation_id),
            "metric_code": inp.metric_code,
            "value": str(inp.value),
        }
        for role, inp in resolved_inputs.items()
    }
    input_units_snapshot = {role: inp.unit for role, inp in resolved_inputs.items()}
    periods_snapshot = {
        role: {
            "reporting_period_type": inp.reporting_period_type,
            "period_start": inp.period_start.isoformat() if inp.period_start else None,
            "period_end": inp.period_end.isoformat() if inp.period_end else None,
            "observation_timestamp": (
                inp.observation_timestamp.isoformat() if inp.observation_timestamp else None
            ),
        }
        for role, inp in resolved_inputs.items()
    }

    calc_record = CalculationRecord(
        workspace_id=workspace_id,
        company_id=payload.company_id,
        security_id=payload.security_id,
        metric_name=result_spec.metric_name,
        formula=result_spec.formula,
        formula_version=result_spec.formula_version,
        status=result_spec.status.value,
        input_observation_ids=[str(inp.observation_id) for inp in resolved_inputs.values()],
        input_values=input_values_snapshot,
        input_units=input_units_snapshot,
        reporting_periods=periods_snapshot,
        currency=result_spec.currency,
        output_value=result_spec.output_value,
        output_unit=result_spec.output_unit,
        validation_status=(
            "validated" if result_spec.status == CalculationStatus.VALID else "invalid"
        ),
        warnings=result_spec.warnings,
        error_message=result_spec.error_message,
        evidence_id=ev_ids[0] if len(ev_ids) == 1 else None,
        calculated_by=actor_user_id,
        calculated_at=now,
        created_at=now,
    )
    db.add(calc_record)
    await db.flush()

    # Link calculation back to every input observation's lineage
    for role, inp in resolved_inputs.items():
        parent_type = (
            "market_data" if inp.metric_code == "MARKET_CLOSE_PRICE" else "financial_metric"
        )
        db.add(
            DataLineageLink(
                workspace_id=workspace_id,
                entity_type="calculation",
                entity_id=calc_record.id,
                calculation_id=calc_record.id,
                parent_entity_type=parent_type,
                parent_entity_id=inp.observation_id,
                transformations=[
                    {
                        "stage": "deterministic_calculation",
                        "role": role,
                        "metric_name": calc_record.metric_name,
                        "formula": calc_record.formula,
                        "formula_version": calc_record.formula_version,
                    }
                ],
                lineage_version="1.0.0",
                created_at=now,
            )
        )

    add_audit_event(
        db,
        action="calculation.executed",
        outcome="success" if result_spec.status == CalculationStatus.VALID else "failure",
        actor_user_id=actor_user_id,
        workspace_id=workspace_id,
        resource_type="calculation_record",
        resource_id=str(calc_record.id),
        request_id=request_id,
        metadata={
            "metric_name": calc_record.metric_name,
            "formula_version": calc_record.formula_version,
            "status": calc_record.status,
            "input_count": len(resolved_inputs),
        },
    )
    await db.commit()
    return calc_record
