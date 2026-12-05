"""Layer E: Provenance, content hash integrity, and workspace source validation."""

from datetime import UTC
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.evidence import EvidenceRecord
from app.models.mcp_execution import MCPExecution
from app.models.raw_data_record import RawDataRecord
from app.models.source import Source
from app.processing.acquisition.raw_store import compute_content_hash
from app.schemas.processing import ValidationIssue


async def validate_provenance(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    raw_record: RawDataRecord,
) -> tuple[list[str], list[ValidationIssue]]:
    """Verify source registry, gateway attribution, hash integrity, and workspace evidence."""
    rules: list[str] = [
        "provenance.source_exists",
        "provenance.retrieval_timestamp",
        "provenance.content_hash_integrity",
        "provenance.evidence_workspace_scope",
        "provenance.gateway_attribution",
    ]
    issues: list[ValidationIssue] = []

    source = await db.scalar(select(Source).where(Source.id == raw_record.source_id))
    if source is None or not source.is_active:
        issues.append(
            ValidationIssue(
                rule="provenance.source_exists",
                severity="error",
                field="source_id",
                message="Referenced source does not exist or is inactive",
            )
        )

    if raw_record.retrieval_timestamp is None or raw_record.retrieval_timestamp.tzinfo is None:
        issues.append(
            ValidationIssue(
                rule="provenance.retrieval_timestamp",
                severity="error",
                field="retrieval_timestamp",
                message="Raw record must carry timezone-aware UTC retrieval_timestamp",
            )
        )
    else:
        _ = raw_record.retrieval_timestamp.astimezone(UTC)

    expected_hash = compute_content_hash(raw_record.payload)
    if expected_hash != raw_record.content_hash:
        issues.append(
            ValidationIssue(
                rule="provenance.content_hash_integrity",
                severity="error",
                field="content_hash",
                message="Stored raw payload content_hash does not match SHA-256 payload digest",
            )
        )

    if raw_record.gateway_execution_id is None:
        issues.append(
            ValidationIssue(
                rule="provenance.gateway_attribution",
                severity="error",
                field="gateway_execution_id",
                message="Raw record is missing mandatory Phase 4 MCP gateway_execution_id",
            )
        )
    else:
        exec_row = await db.scalar(
            select(MCPExecution).where(
                MCPExecution.workspace_id == workspace_id,
                MCPExecution.id == raw_record.gateway_execution_id,
            )
        )
        if exec_row is None:
            issues.append(
                ValidationIssue(
                    rule="provenance.gateway_attribution",
                    severity="error",
                    field="gateway_execution_id",
                    message="Gateway execution record missing or outside active workspace",
                )
            )
        elif exec_row.original_provider_code != raw_record.provider_code and (
            exec_row.provider_code != raw_record.provider_code
        ):
            issues.append(
                ValidationIssue(
                    rule="provenance.gateway_attribution",
                    severity="error",
                    field="provider_code",
                    message="Raw record provider_code mismatches MCP gateway execution attribution",
                )
            )

    if raw_record.evidence_id is not None:
        ev = await db.scalar(
            select(EvidenceRecord).where(
                EvidenceRecord.workspace_id == workspace_id,
                EvidenceRecord.id == raw_record.evidence_id,
            )
        )
        if ev is None:
            issues.append(
                ValidationIssue(
                    rule="provenance.evidence_workspace_scope",
                    severity="error",
                    field="evidence_id",
                    message="Evidence reference does not belong to active workspace",
                )
            )
        elif ev.source_url and not (
            ev.source_url.startswith("https://") or ev.source_url.startswith("http://")
        ):
            issues.append(
                ValidationIssue(
                    rule="provenance.evidence_workspace_scope",
                    severity="error",
                    field="source_url",
                    message="Evidence source_url must use a valid http/https scheme",
                )
            )

    return rules, issues
