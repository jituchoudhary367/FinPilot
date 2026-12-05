"""Pipeline stages wiring acquisition, extraction, normalization, validation, reconciliation."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppException
from app.core.processing_types import (
    ProcessingDomain,
    ProcessingStatus,
    ReconciliationConflictStatus,
    ValidationOutcomeStatus,
)
from app.core.reference_data import (
    EvidenceEntityType,
    EvidenceType,
    EvidenceValidationStatus,
)
from app.db.session import set_db_tenant_context
from app.mcp.connection_manager import MCPConnectionManager
from app.mcp.telemetry import MCPTelemetryRegistry
from app.models.company import Company
from app.models.data_lineage_link import DataLineageLink
from app.models.economic_indicator import EconomicIndicator
from app.models.evidence import EvidenceRecord
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement
from app.models.market_data import MarketData
from app.models.raw_data_record import RawDataRecord
from app.models.security import Security
from app.models.validation_result import ValidationResult
from app.processing.acquisition.gateway_client import acquire_via_mcp_gateway
from app.processing.acquisition.raw_store import store_raw_data_record
from app.processing.extractors.economic_data_extractor import EconomicDataExtractor
from app.processing.extractors.financial_statement_extractor import FinancialStatementExtractor
from app.processing.extractors.market_data_extractor import MarketDataExtractor
from app.processing.extractors.sec_extractor import SECExtractor
from app.processing.normalization.financial_normalizer import normalize_extraction_batch
from app.processing.pipeline.base import ProcessingStage
from app.processing.pipeline.context import PipelineContext, ValidatedObservationPackage
from app.processing.reconciliation.reconciliation_service import reconcile_financial_metric
from app.processing.validation.engine import validate_observation_batch
from app.schemas.processing import ProcessingRunCreateRequest

_EXTRACTORS = {
    ProcessingDomain.SEC_FINANCIALS: SECExtractor(),
    ProcessingDomain.FINANCIAL_STATEMENTS: FinancialStatementExtractor(),
    ProcessingDomain.MARKET_DATA: MarketDataExtractor(),
    ProcessingDomain.ECONOMIC_DATA: EconomicDataExtractor(),
}


class AcquisitionAndPreservationStage(ProcessingStage):
    """Stage 1: Acquire raw payload via MCP Gateway and store immutable RawDataRecord."""

    stage_name = "acquisition_and_preservation"
    stage_order = 1

    def __init__(
        self,
        db: AsyncSession,
        *,
        payload: ProcessingRunCreateRequest,
        settings: Settings,
        redis_client: Redis | None,
        connection_manager: MCPConnectionManager,
        telemetry: MCPTelemetryRegistry,
        request_id: str | None,
    ) -> None:
        self.db = db
        self.payload = payload
        self.settings = settings
        self.redis_client = redis_client
        self.connection_manager = connection_manager
        self.telemetry = telemetry
        self.request_id = request_id

    async def execute(self, context: PipelineContext) -> dict[str, int]:
        if self.payload.raw_record_id is not None:
            existing = await self.db.scalar(
                select(RawDataRecord).where(
                    RawDataRecord.workspace_id == context.workspace_id,
                    RawDataRecord.id == self.payload.raw_record_id,
                )
            )
            if existing is None:
                raise AppException(
                    "Referenced raw_record_id was not found in this workspace",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="raw_record_not_found",
                )
            context.raw_record = existing
            context.retrieval_timestamp = existing.retrieval_timestamp
            context.run.raw_record_id = existing.id
            context.run.gateway_execution_id = existing.gateway_execution_id
            context.run.status = ProcessingStatus.STORED.value
            context.stage_outputs[self.stage_name] = {
                "raw_record_id": str(existing.id),
                "reprocessed": True,
                "content_hash": existing.content_hash,
                "version": existing.version,
            }
            return {"records_in": 1, "records_out": 1, "records_failed": 0}

        if self.payload.server_id is None:
            raise AppException(
                "server_id is required when raw_record_id is omitted",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="missing_server_id",
            )
        try:
            gw_resp = await acquire_via_mcp_gateway(
                self.db,
                workspace_id=context.workspace_id,
                actor_user_id=context.actor_user_id,
                server_id=self.payload.server_id,
                tool_id=self.payload.tool_id,
                tool_name=self.payload.tool_name,
                agent_identity=self.payload.agent_identity,
                arguments=self.payload.arguments,
                bypass_cache=self.payload.bypass_cache,
                correlation_id=str(context.run.id),
                settings=self.settings,
                redis_client=self.redis_client,
                connection_manager=self.connection_manager,
                telemetry=self.telemetry,
                request_id=self.request_id,
            )
        finally:
            # Phase 4 MCP gateway commits its own execution/audit transaction; restore RLS context.
            await set_db_tenant_context(
                self.db, user_id=context.actor_user_id, workspace_id=context.workspace_id
            )
        context.gateway_response = gw_resp
        context.retrieval_timestamp = gw_resp.retrieved_at

        evidence_type = {
            ProcessingDomain.SEC_FINANCIALS: EvidenceType.REGULATORY_FILING.value,
            ProcessingDomain.FINANCIAL_STATEMENTS: EvidenceType.FINANCIAL_STATEMENT.value,
            ProcessingDomain.MARKET_DATA: EvidenceType.MARKET_OBSERVATION.value,
            ProcessingDomain.ECONOMIC_DATA: EvidenceType.ECONOMIC_OBSERVATION.value,
        }[context.domain]

        evidence = EvidenceRecord(
            workspace_id=context.workspace_id,
            source_id=context.source_id,
            evidence_type=evidence_type,
            entity_type=EvidenceEntityType.OTHER.value,
            external_id=str(gw_resp.execution_id),
            title=f"{gw_resp.provider_code} {gw_resp.tool_name} acquisition",
            retrieval_timestamp=gw_resp.retrieved_at,
            metadata_json={
                "provider_code": gw_resp.provider_code,
                "original_provider_code": gw_resp.source_metadata.original_provider_code,
                "fallback_used": gw_resp.source_metadata.fallback_used,
                "server_id": str(gw_resp.server_id),
                "tool_id": str(gw_resp.tool_id),
                "gateway_execution_id": str(gw_resp.execution_id),
            },
            validation_status=EvidenceValidationStatus.RETRIEVED.value,
            created_at=datetime.now(tz=UTC),
        )
        self.db.add(evidence)
        await self.db.flush()

        raw_record, identical_hashes = await store_raw_data_record(
            self.db,
            workspace_id=context.workspace_id,
            actor_user_id=context.actor_user_id,
            source_id=context.source_id,
            domain=context.domain,
            provider_code=gw_resp.source_metadata.original_provider_code,
            tool_name=gw_resp.tool_name,
            mcp_server_id=gw_resp.server_id,
            mcp_tool_id=gw_resp.tool_id,
            gateway_execution_id=gw_resp.execution_id,
            evidence_id=evidence.id,
            raw_result=gw_resp.result,
            original_metadata=gw_resp.source_metadata.model_dump(mode="json"),
            retrieval_timestamp=gw_resp.retrieved_at,
            supersedes_raw_record_id=self.payload.supersedes_raw_record_id,
        )
        evidence.content_hash = raw_record.content_hash
        evidence.publication_date = raw_record.publication_date

        context.raw_record = raw_record
        context.run.raw_record_id = raw_record.id
        context.run.gateway_execution_id = gw_resp.execution_id
        context.run.status = ProcessingStatus.STORED.value
        context.stage_outputs[self.stage_name] = {
            "raw_record_id": str(raw_record.id),
            "evidence_id": str(evidence.id),
            "gateway_execution_id": str(gw_resp.execution_id),
            "content_hash": raw_record.content_hash,
            "version": raw_record.version,
            "duplicate_content_matches": [str(x) for x in identical_hashes],
        }
        return {"records_in": 1, "records_out": 1, "records_failed": 0}


class ExtractionStage(ProcessingStage):
    """Stage 2: Execute provider/domain-aware extraction into typed intermediate records."""

    stage_name = "extraction_and_parsing"
    stage_order = 2

    async def execute(self, context: PipelineContext) -> dict[str, int]:
        if context.raw_record is None:
            raise AppException(
                "Missing raw_record in pipeline context",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="missing_raw_record",
            )
        context.run.status = ProcessingStatus.EXTRACTING.value
        extractor = _EXTRACTORS[context.domain]
        batch = extractor.extract(
            context.raw_record.payload, provider_code=context.raw_record.provider_code
        )
        context.extraction_batch = batch
        extracted_count = (
            len(batch.financial_facts)
            + len(batch.market_observations)
            + len(batch.economic_observations)
        )
        failed_count = len(batch.record_errors)
        if failed_count > 0:
            context.has_partial_failures = True
        context.run.status = ProcessingStatus.EXTRACTED.value
        context.stage_outputs[self.stage_name] = {
            "extracted_count": extracted_count,
            "record_error_count": failed_count,
            "record_errors": batch.record_errors,
        }
        if extracted_count == 0 and failed_count > 0:
            raise AppException(
                "Extraction yielded zero valid intermediate records",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="extraction_failed",
            )
        return {
            "records_in": extracted_count + failed_count,
            "records_out": extracted_count,
            "records_failed": failed_count,
        }


class NormalizationStage(ProcessingStage):
    """Stage 3: Deterministic metric mapping, decimal, unit, currency, and period normalization."""

    stage_name = "normalization"
    stage_order = 3

    async def execute(self, context: PipelineContext) -> dict[str, int]:
        if context.extraction_batch is None:
            raise AppException(
                "Missing extraction_batch in pipeline context",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="missing_extraction_batch",
            )
        context.run.status = ProcessingStatus.NORMALIZING.value
        normalized = normalize_extraction_batch(
            context.extraction_batch,
            target_currency=context.target_currency,
            exchange_rate=context.exchange_rate,
        )
        context.normalized_observations = normalized
        err_count = sum(1 for item in normalized if item.normalization_errors)
        if err_count > 0:
            context.has_partial_failures = True
        context.run.status = ProcessingStatus.NORMALIZED.value
        context.stage_outputs[self.stage_name] = {
            "normalized_count": len(normalized),
            "records_with_errors": err_count,
        }
        return {
            "records_in": len(normalized),
            "records_out": len(normalized),
            "records_failed": err_count,
        }


class ValidationStage(ProcessingStage):
    """Stage 4: Run 5-layer validation and persist ValidationResult records."""

    stage_name = "validation"
    stage_order = 4

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def execute(self, context: PipelineContext) -> dict[str, int]:
        if context.raw_record is None:
            raise AppException(
                "Missing raw_record in pipeline context",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="missing_raw_record",
            )
        context.run.status = ProcessingStatus.VALIDATING.value
        reports = await validate_observation_batch(
            self.db,
            workspace_id=context.workspace_id,
            raw_record=context.raw_record,
            observations=context.normalized_observations,
        )

        valid_out = 0
        invalid_out = 0
        for idx, (obs, report) in enumerate(
            zip(context.normalized_observations, reports, strict=True)
        ):
            snapshot = obs.model_dump(mode="json")
            vr = ValidationResult(
                workspace_id=context.workspace_id,
                run_id=context.run.id,
                raw_record_id=context.raw_record.id,
                entity_type=obs.entity_type,
                entity_id=None,
                validation_status=report.validation_status.value,
                validator_version=report.validator_version,
                rules_executed=report.rules_executed,
                errors=[e.model_dump(mode="json") for e in report.errors],
                warnings=[w.model_dump(mode="json") for w in report.warnings],
                unresolved_issues=[u.model_dump(mode="json") for u in report.unresolved_issues],
                observation_snapshot=snapshot,
                validated_at=report.validated_at,
                created_at=datetime.now(tz=UTC),
            )
            self.db.add(vr)
            await self.db.flush()

            pkg = ValidatedObservationPackage(
                index=idx,
                observation=obs,
                report=report,
                validation_result_id=vr.id,
            )
            context.validated_packages.append(pkg)

            if report.validation_status in (
                ValidationOutcomeStatus.VALID,
                ValidationOutcomeStatus.VALID_WITH_WARNINGS,
            ):
                valid_out += 1
            elif report.validation_status == ValidationOutcomeStatus.REQUIRES_REVIEW:
                invalid_out += 1
                context.requires_review = True
            else:
                invalid_out += 1
                context.has_partial_failures = True

        context.stage_outputs[self.stage_name] = {
            "total_validated": len(reports),
            "passed_count": valid_out,
            "blocked_count": invalid_out,
        }
        return {
            "records_in": len(reports),
            "records_out": valid_out,
            "records_failed": invalid_out,
        }


class ReconciliationAndPersistenceStage(ProcessingStage):
    """Stage 5: Promote passed observations to Phase 3 tables, reconcile, and link lineage."""

    stage_name = "reconciliation_and_persistence"
    stage_order = 5

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def execute(self, context: PipelineContext) -> dict[str, int]:
        if context.raw_record is None:
            raise AppException(
                "Missing raw_record in pipeline context",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                code="missing_raw_record",
            )
        promoted_count = 0
        blocked_count = 0
        conflicts_count = 0

        company: Company | None = None
        if context.company_id is not None:
            company = await self.db.scalar(
                select(Company).where(
                    Company.workspace_id == context.workspace_id,
                    Company.id == context.company_id,
                )
            )
            if company is None:
                raise AppException(
                    "Referenced company was not found in this workspace",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="company_not_found",
                )

        security: Security | None = None
        if context.security_id is not None:
            security = await self.db.scalar(
                select(Security).where(
                    Security.workspace_id == context.workspace_id,
                    Security.id == context.security_id,
                )
            )
            if security is None:
                raise AppException(
                    "Referenced security was not found in this workspace",
                    status_code=status.HTTP_404_NOT_FOUND,
                    code="security_not_found",
                )

        statement_cache: dict[tuple[str, str, int, Any, Any], FinancialStatement] = {}
        now = datetime.now(tz=UTC)

        for pkg in context.validated_packages:
            obs = pkg.observation
            if pkg.report.validation_status not in (
                ValidationOutcomeStatus.VALID,
                ValidationOutcomeStatus.VALID_WITH_WARNINGS,
            ):
                blocked_count += 1
                # Link validation result to raw evidence even when blocked from validated tables
                self.db.add(
                    DataLineageLink(
                        workspace_id=context.workspace_id,
                        run_id=context.run.id,
                        entity_type="validation_result",
                        entity_id=pkg.validation_result_id,  # type: ignore[arg-type]
                        source_id=context.source_id,
                        evidence_id=context.raw_record.evidence_id,
                        raw_record_id=context.raw_record.id,
                        gateway_execution_id=context.raw_record.gateway_execution_id,
                        validation_result_id=pkg.validation_result_id,
                        transformations=obs.transformations,
                        lineage_version="1.0.0",
                        created_at=now,
                    )
                )
                continue

            if obs.domain in (
                ProcessingDomain.SEC_FINANCIALS,
                ProcessingDomain.FINANCIAL_STATEMENTS,
            ):
                if company is None:
                    # Without company_id, record provenance without mutating company tables
                    continue
                metric_code = (
                    obs.metric_mapping.canonical_metric_code if obs.metric_mapping else None
                )
                if not metric_code or obs.period_start is None or obs.period_end is None:
                    blocked_count += 1
                    continue

                stmt_id: UUID | None = None
                if obs.statement_type is not None and obs.normalized_currency and obs.fiscal_year:
                    skey = (
                        obs.statement_type.value,
                        str(obs.reporting_period_type),
                        int(obs.fiscal_year),
                        obs.period_start,
                        obs.period_end,
                    )
                    fs = statement_cache.get(skey)
                    if fs is None:
                        fs = await self.db.scalar(
                            select(FinancialStatement).where(
                                FinancialStatement.workspace_id == context.workspace_id,
                                FinancialStatement.company_id == company.id,
                                FinancialStatement.statement_type == obs.statement_type.value,
                                FinancialStatement.reporting_period_type
                                == str(obs.reporting_period_type),
                                FinancialStatement.fiscal_year == int(obs.fiscal_year),
                                FinancialStatement.period_start == obs.period_start,
                                FinancialStatement.period_end == obs.period_end,
                                FinancialStatement.source_id == context.source_id,
                            )
                        )
                    if fs is None:
                        fs = FinancialStatement(
                            workspace_id=context.workspace_id,
                            company_id=company.id,
                            statement_type=obs.statement_type.value,
                            reporting_period_type=str(obs.reporting_period_type),
                            fiscal_year=int(obs.fiscal_year),
                            period_start=obs.period_start,
                            period_end=obs.period_end,
                            publication_date=obs.publication_date or obs.period_end,
                            filing_date=obs.filing_date,
                            currency=obs.normalized_currency,
                            reporting_standard=obs.accession_number,
                            methodology_notes=obs.methodology_notes,
                            source_id=context.source_id,
                            evidence_id=context.raw_record.evidence_id,
                            created_at=now,
                            updated_at=now,
                        )
                        self.db.add(fs)
                        await self.db.flush()
                    statement_cache[skey] = fs
                    stmt_id = fs.id

                existing_same_src = await self.db.scalar(
                    select(FinancialMetric).where(
                        FinancialMetric.workspace_id == context.workspace_id,
                        FinancialMetric.company_id == company.id,
                        FinancialMetric.metric_code == metric_code,
                        FinancialMetric.reporting_period_type == str(obs.reporting_period_type),
                        FinancialMetric.period_start == obs.period_start,
                        FinancialMetric.period_end == obs.period_end,
                        FinancialMetric.source_id == context.source_id,
                    )
                )

                rec_row = await reconcile_financial_metric(
                    self.db,
                    workspace_id=context.workspace_id,
                    run_id=context.run.id,
                    company_id=company.id,
                    source_id=context.source_id,
                    candidate=obs,
                    candidate_metric_id=existing_same_src.id if existing_same_src else None,
                )
                if rec_row is not None:
                    pkg.reconciliation_id = rec_row.id
                    if rec_row.conflict_status in (
                        ReconciliationConflictStatus.UNRESOLVED_CONFLICT.value,
                        ReconciliationConflictStatus.RESTATED.value,
                        ReconciliationConflictStatus.INCOMPATIBLE_COMPARISON.value,
                    ):
                        conflicts_count += 1

                if existing_same_src is None:
                    fm = FinancialMetric(
                        workspace_id=context.workspace_id,
                        company_id=company.id,
                        statement_id=stmt_id,
                        metric_code=metric_code,
                        metric_name=(
                            obs.metric_mapping.canonical_metric_name
                            or obs.metric_mapping.original_label
                            if obs.metric_mapping
                            else metric_code
                        ),
                        metric_type=(
                            obs.metric_mapping.metric_type if obs.metric_mapping else "other"
                        ),
                        value=obs.normalized_value or Decimal("0"),
                        original_value=obs.original_value,
                        unit=str(obs.normalized_unit),
                        currency=obs.normalized_currency,
                        period_start=obs.period_start,
                        period_end=obs.period_end,
                        reporting_period_type=str(obs.reporting_period_type),
                        source_id=context.source_id,
                        evidence_id=context.raw_record.evidence_id,
                        created_at=now,
                    )
                    self.db.add(fm)
                    await self.db.flush()
                    target_id = fm.id
                else:
                    if (
                        rec_row is not None
                        and rec_row.conflict_status == ReconciliationConflictStatus.RESTATED.value
                    ):
                        # Prior value is already preserved in rec_row.comparison_criteria
                        existing_same_src.value = obs.normalized_value or Decimal("0")
                        existing_same_src.original_value = obs.original_value
                        existing_same_src.evidence_id = context.raw_record.evidence_id
                        await self.db.flush()
                    target_id = existing_same_src.id

                if (
                    rec_row is not None
                    and rec_row.selected_observation_id is None
                    and (rec_row.conflict_status == ReconciliationConflictStatus.NO_CONFLICT.value)
                ):
                    rec_row.selected_observation_id = target_id

                pkg.persisted_entity_type = "financial_metric"
                pkg.persisted_entity_id = target_id
                promoted_count += 1

            elif obs.domain == ProcessingDomain.MARKET_DATA:
                if security is None or obs.observation_timestamp is None:
                    continue
                existing_md = await self.db.scalar(
                    select(MarketData).where(
                        MarketData.workspace_id == context.workspace_id,
                        MarketData.security_id == security.id,
                        MarketData.observation_timestamp == obs.observation_timestamp,
                        MarketData.data_frequency == str(obs.frequency),
                        MarketData.source_id == context.source_id,
                    )
                )
                if existing_md is None:
                    md = MarketData(
                        workspace_id=context.workspace_id,
                        security_id=security.id,
                        observation_timestamp=obs.observation_timestamp,
                        open_price=obs.open_price or Decimal("0"),
                        high_price=obs.high_price or Decimal("0"),
                        low_price=obs.low_price or Decimal("0"),
                        close_price=obs.close_price or Decimal("0"),
                        adjusted_close=obs.adjusted_close,
                        volume=obs.volume,
                        currency=str(obs.normalized_currency),
                        data_frequency=str(obs.frequency),
                        source_id=context.source_id,
                        evidence_id=context.raw_record.evidence_id,
                        created_at=now,
                    )
                    self.db.add(md)
                    await self.db.flush()
                    target_id = md.id
                else:
                    target_id = existing_md.id
                pkg.persisted_entity_type = "market_data"
                pkg.persisted_entity_id = target_id
                promoted_count += 1

            elif obs.domain == ProcessingDomain.ECONOMIC_DATA:
                existing_ec = await self.db.scalar(
                    select(EconomicIndicator).where(
                        EconomicIndicator.workspace_id == context.workspace_id,
                        EconomicIndicator.indicator_code == str(obs.indicator_code),
                        EconomicIndicator.geographic_scope == str(obs.geographic_scope),
                        EconomicIndicator.country_code == obs.country_code,
                        EconomicIndicator.observation_period == str(obs.observation_period),
                        EconomicIndicator.frequency == str(obs.frequency),
                        EconomicIndicator.revision_number == obs.revision_number,
                        EconomicIndicator.source_id == context.source_id,
                    )
                )
                if existing_ec is None:
                    ec = EconomicIndicator(
                        workspace_id=context.workspace_id,
                        indicator_code=str(obs.indicator_code),
                        indicator_name=str(obs.indicator_name or obs.indicator_code),
                        country_code=obs.country_code,
                        geographic_scope=str(obs.geographic_scope),
                        observation_period=str(obs.observation_period),
                        period_start=obs.period_start,
                        period_end=obs.period_end,
                        value=obs.normalized_value or Decimal("0"),
                        unit=str(obs.normalized_unit),
                        currency=obs.normalized_currency,
                        frequency=str(obs.frequency),
                        publication_date=obs.publication_date,
                        revision_number=obs.revision_number,
                        source_id=context.source_id,
                        evidence_id=context.raw_record.evidence_id,
                        created_at=now,
                    )
                    self.db.add(ec)
                    await self.db.flush()
                    target_id = ec.id
                else:
                    target_id = existing_ec.id
                pkg.persisted_entity_type = "economic_indicator"
                pkg.persisted_entity_id = target_id
                promoted_count += 1

            if pkg.persisted_entity_id is not None and pkg.validation_result_id is not None:
                vr_row = await self.db.scalar(
                    select(ValidationResult).where(
                        ValidationResult.workspace_id == context.workspace_id,
                        ValidationResult.id == pkg.validation_result_id,
                    )
                )
                if vr_row is not None:
                    vr_row.entity_id = pkg.persisted_entity_id
                self.db.add(
                    DataLineageLink(
                        workspace_id=context.workspace_id,
                        run_id=context.run.id,
                        entity_type=str(pkg.persisted_entity_type),
                        entity_id=pkg.persisted_entity_id,
                        source_id=context.source_id,
                        evidence_id=context.raw_record.evidence_id,
                        raw_record_id=context.raw_record.id,
                        gateway_execution_id=context.raw_record.gateway_execution_id,
                        validation_result_id=pkg.validation_result_id,
                        reconciliation_id=pkg.reconciliation_id,
                        transformations=obs.transformations,
                        lineage_version="1.0.0",
                        created_at=now,
                    )
                )

        if promoted_count > 0 and context.raw_record.evidence_id is not None:
            ev_row = await self.db.scalar(
                select(EvidenceRecord).where(
                    EvidenceRecord.workspace_id == context.workspace_id,
                    EvidenceRecord.id == context.raw_record.evidence_id,
                )
            )
            if ev_row is not None:
                ev_row.validation_status = EvidenceValidationStatus.VALIDATED.value

        context.stage_outputs[self.stage_name] = {
            "promoted_count": promoted_count,
            "blocked_count": blocked_count,
            "conflicts_or_restatements": conflicts_count,
        }
        return {
            "records_in": len(context.validated_packages),
            "records_out": promoted_count,
            "records_failed": blocked_count,
        }
