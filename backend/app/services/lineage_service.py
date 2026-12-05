"""End-to-end provenance and calculation lineage reconstruction service."""

from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.models.calculation_record import CalculationRecord
from app.models.data_lineage_link import DataLineageLink
from app.models.economic_indicator import EconomicIndicator
from app.models.evidence import EvidenceRecord
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement
from app.models.market_data import MarketData
from app.models.raw_data_record import RawDataRecord
from app.models.reconciliation_record import ReconciliationRecord
from app.models.validation_result import ValidationResult
from app.repositories.processing_repository import ProcessingRepository
from app.schemas.processing import (
    CalculationRecordResponse,
    LineageNodeResponse,
    ProvenanceLineageResponse,
    RawDataRecordResponse,
    ReconciliationRecordResponse,
    ValidationResultResponse,
)


async def _verify_entity_exists_in_workspace(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    entity_type: str,
    entity_id: UUID,
) -> bool:
    model_map: dict[str, type[object]] = {
        "financial_metric": FinancialMetric,
        "financial_statement": FinancialStatement,
        "market_data": MarketData,
        "economic_indicator": EconomicIndicator,
        "raw_data_record": RawDataRecord,
        "validation_result": ValidationResult,
        "reconciliation_record": ReconciliationRecord,
        "calculation": CalculationRecord,
        "evidence_record": EvidenceRecord,
    }
    model_cls = model_map.get(entity_type)
    if model_cls is None:
        return False
    row = await db.scalar(
        select(model_cls.id).where(  # type: ignore[attr-defined]
            model_cls.workspace_id == workspace_id,  # type: ignore[attr-defined]
            model_cls.id == entity_id,  # type: ignore[attr-defined]
        )
    )
    return row is not None


async def build_entity_lineage(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    entity_type: str,
    entity_id: UUID,
) -> ProvenanceLineageResponse:
    """Reconstruct complete lineage from domain metric or calculation back to raw MCP evidence."""
    exists = await _verify_entity_exists_in_workspace(
        db, workspace_id=workspace_id, entity_type=entity_type, entity_id=entity_id
    )
    links = await ProcessingRepository.list_lineage_for_entity(
        db, workspace_id, entity_type=entity_type, entity_id=entity_id
    )
    if not exists and not links:
        raise AppException(
            f"Provenance entity '{entity_type}:{entity_id}' was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="provenance_entity_not_found",
        )

    all_links: list[DataLineageLink] = list(links)
    # Traverse upstream parent observations (calculation -> metric/market_data)
    for link in list(links):
        if link.parent_entity_type and link.parent_entity_id:
            upstream = await ProcessingRepository.list_lineage_for_entity(
                db,
                workspace_id,
                entity_type=link.parent_entity_type,
                entity_id=link.parent_entity_id,
            )
            seen_ids = {item.id for item in all_links}
            for up in upstream:
                if up.id not in seen_ids:
                    all_links.append(up)
                    seen_ids.add(up.id)

    raw_ids = {lnk.raw_record_id for lnk in all_links if lnk.raw_record_id is not None}
    if entity_type == "raw_data_record":
        raw_ids.add(entity_id)

    val_ids = {
        lnk.validation_result_id for lnk in all_links if lnk.validation_result_id is not None
    }
    if entity_type == "validation_result":
        val_ids.add(entity_id)

    rec_ids = {lnk.reconciliation_id for lnk in all_links if lnk.reconciliation_id is not None}
    if entity_type == "reconciliation_record":
        rec_ids.add(entity_id)

    calc_ids = {lnk.calculation_id for lnk in all_links if lnk.calculation_id is not None}
    if entity_type == "calculation":
        calc_ids.add(entity_id)

    raw_rows = (
        list(
            (
                await db.scalars(
                    select(RawDataRecord).where(
                        RawDataRecord.workspace_id == workspace_id,
                        RawDataRecord.id.in_(raw_ids),
                    )
                )
            ).all()
        )
        if raw_ids
        else []
    )
    val_rows = (
        list(
            (
                await db.scalars(
                    select(ValidationResult).where(
                        ValidationResult.workspace_id == workspace_id,
                        ValidationResult.id.in_(val_ids),
                    )
                )
            ).all()
        )
        if val_ids
        else []
    )
    rec_rows = (
        list(
            (
                await db.scalars(
                    select(ReconciliationRecord).where(
                        ReconciliationRecord.workspace_id == workspace_id,
                        ReconciliationRecord.id.in_(rec_ids),
                    )
                )
            ).all()
        )
        if rec_ids
        else []
    )
    calc_rows = (
        list(
            (
                await db.scalars(
                    select(CalculationRecord).where(
                        CalculationRecord.workspace_id == workspace_id,
                        CalculationRecord.id.in_(calc_ids),
                    )
                )
            ).all()
        )
        if calc_ids
        else []
    )

    ev_ids = sorted(
        {
            *{lnk.evidence_id for lnk in all_links if lnk.evidence_id is not None},
            *{r.evidence_id for r in raw_rows if r.evidence_id is not None},
        }
    )
    src_ids = sorted(
        {
            *{lnk.source_id for lnk in all_links if lnk.source_id is not None},
            *{r.source_id for r in raw_rows},
        }
    )
    gw_ids = sorted(
        {
            *{
                lnk.gateway_execution_id
                for lnk in all_links
                if lnk.gateway_execution_id is not None
            },
            *{r.gateway_execution_id for r in raw_rows if r.gateway_execution_id is not None},
        }
    )

    return ProvenanceLineageResponse(
        workspace_id=workspace_id,
        entity_type=entity_type,
        entity_id=entity_id,
        lineage_links=[LineageNodeResponse.model_validate(item) for item in all_links],
        raw_records=[RawDataRecordResponse.model_validate(item) for item in raw_rows],
        validation_results=[ValidationResultResponse.model_validate(item) for item in val_rows],
        reconciliation_records=[
            ReconciliationRecordResponse.model_validate(item) for item in rec_rows
        ],
        calculations=[CalculationRecordResponse.model_validate(item) for item in calc_rows],
        evidence_ids=ev_ids,
        source_ids=src_ids,
        gateway_execution_ids=gw_ids,
    )
