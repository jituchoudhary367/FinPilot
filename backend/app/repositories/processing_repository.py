"""Workspace-scoped repositories for Phase 5 Financial Data Processing Engine."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calculation_record import CalculationRecord
from app.models.data_lineage_link import DataLineageLink
from app.models.data_processing_run import DataProcessingRun, DataProcessingStage
from app.models.raw_data_record import RawDataRecord
from app.models.reconciliation_record import ReconciliationRecord
from app.models.validation_result import ValidationResult
from app.repositories.base import apply_exact_filters, paginate_scalars


class ProcessingRepository:
    """Data access helpers for processing runs, raw records, validations, and reconciliations."""

    @staticmethod
    async def get_run_by_id(
        db: AsyncSession, workspace_id: UUID, run_id: UUID
    ) -> DataProcessingRun | None:
        return await db.scalar(
            select(DataProcessingRun).where(
                DataProcessingRun.workspace_id == workspace_id,
                DataProcessingRun.id == run_id,
            )
        )

    @staticmethod
    async def get_run_by_idempotency(
        db: AsyncSession, workspace_id: UUID, idempotency_key: str
    ) -> DataProcessingRun | None:
        return await db.scalar(
            select(DataProcessingRun).where(
                DataProcessingRun.workspace_id == workspace_id,
                DataProcessingRun.idempotency_key == idempotency_key,
            )
        )

    @staticmethod
    async def list_runs(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        domain: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[DataProcessingRun], int]:
        stmt = select(DataProcessingRun).where(DataProcessingRun.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                DataProcessingRun.domain == domain if domain is not None else None,
                DataProcessingRun.status == status if status is not None else None,
            ],
        ).order_by(DataProcessingRun.created_at.desc(), DataProcessingRun.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def list_stages_for_run(
        db: AsyncSession, workspace_id: UUID, run_id: UUID
    ) -> list[DataProcessingStage]:
        stmt = (
            select(DataProcessingStage)
            .where(
                DataProcessingStage.workspace_id == workspace_id,
                DataProcessingStage.run_id == run_id,
            )
            .order_by(DataProcessingStage.stage_order.asc())
        )
        return list((await db.scalars(stmt)).all())

    @staticmethod
    async def get_raw_record(
        db: AsyncSession, workspace_id: UUID, raw_record_id: UUID
    ) -> RawDataRecord | None:
        return await db.scalar(
            select(RawDataRecord).where(
                RawDataRecord.workspace_id == workspace_id,
                RawDataRecord.id == raw_record_id,
            )
        )

    @staticmethod
    async def list_raw_records(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        provider_code: str | None = None,
        domain: str | None = None,
        content_hash: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[RawDataRecord], int]:
        stmt = select(RawDataRecord).where(RawDataRecord.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                RawDataRecord.provider_code == provider_code if provider_code is not None else None,
                RawDataRecord.domain == domain if domain is not None else None,
                RawDataRecord.content_hash == content_hash if content_hash is not None else None,
            ],
        ).order_by(RawDataRecord.created_at.desc(), RawDataRecord.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def get_validation_result(
        db: AsyncSession, workspace_id: UUID, validation_id: UUID
    ) -> ValidationResult | None:
        return await db.scalar(
            select(ValidationResult).where(
                ValidationResult.workspace_id == workspace_id,
                ValidationResult.id == validation_id,
            )
        )

    @staticmethod
    async def list_validation_results(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        run_id: UUID | None = None,
        validation_status: str | None = None,
        entity_type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ValidationResult], int]:
        stmt = select(ValidationResult).where(ValidationResult.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                ValidationResult.run_id == run_id if run_id is not None else None,
                ValidationResult.validation_status == validation_status
                if validation_status is not None
                else None,
                ValidationResult.entity_type == entity_type if entity_type is not None else None,
            ],
        ).order_by(ValidationResult.validated_at.desc(), ValidationResult.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def get_reconciliation(
        db: AsyncSession, workspace_id: UUID, reconciliation_id: UUID
    ) -> ReconciliationRecord | None:
        return await db.scalar(
            select(ReconciliationRecord).where(
                ReconciliationRecord.workspace_id == workspace_id,
                ReconciliationRecord.id == reconciliation_id,
            )
        )

    @staticmethod
    async def list_reconciliations(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        conflict_status: str | None = None,
        metric_code: str | None = None,
        conflicts_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ReconciliationRecord], int]:
        stmt = select(ReconciliationRecord).where(ReconciliationRecord.workspace_id == workspace_id)
        if conflicts_only:
            stmt = stmt.where(ReconciliationRecord.conflict_status != "no_conflict")
        stmt = apply_exact_filters(
            stmt,
            [
                ReconciliationRecord.conflict_status == conflict_status
                if conflict_status is not None
                else None,
                ReconciliationRecord.metric_code == metric_code
                if metric_code is not None
                else None,
            ],
        ).order_by(ReconciliationRecord.reconciled_at.desc(), ReconciliationRecord.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def get_calculation(
        db: AsyncSession, workspace_id: UUID, calculation_id: UUID
    ) -> CalculationRecord | None:
        return await db.scalar(
            select(CalculationRecord).where(
                CalculationRecord.workspace_id == workspace_id,
                CalculationRecord.id == calculation_id,
            )
        )

    @staticmethod
    async def list_calculations(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        company_id: UUID | None = None,
        metric_name: str | None = None,
        calc_status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[CalculationRecord], int]:
        stmt = select(CalculationRecord).where(CalculationRecord.workspace_id == workspace_id)
        stmt = apply_exact_filters(
            stmt,
            [
                CalculationRecord.company_id == company_id if company_id is not None else None,
                CalculationRecord.metric_name == metric_name if metric_name is not None else None,
                CalculationRecord.status == calc_status if calc_status is not None else None,
            ],
        ).order_by(CalculationRecord.calculated_at.desc(), CalculationRecord.id.desc())
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    @staticmethod
    async def list_lineage_for_entity(
        db: AsyncSession,
        workspace_id: UUID,
        *,
        entity_type: str,
        entity_id: UUID,
    ) -> list[DataLineageLink]:
        stmt = (
            select(DataLineageLink)
            .where(
                DataLineageLink.workspace_id == workspace_id,
                DataLineageLink.entity_type == entity_type,
                DataLineageLink.entity_id == entity_id,
            )
            .order_by(DataLineageLink.created_at.asc())
        )
        return list((await db.scalars(stmt)).all())
