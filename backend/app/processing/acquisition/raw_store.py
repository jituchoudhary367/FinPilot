"""Immutable raw financial payload preservation and content deduplication."""

import hashlib
import json
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.credentials import redact_payload_metadata
from app.core.errors import AppException
from app.core.processing_types import ProcessingDomain
from app.models.raw_data_record import RawDataRecord


def compute_content_hash(payload: Any) -> str:
    """Compute canonical SHA-256 hash of a raw provider payload."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _extract_publication_date(payload: Any) -> date | None:
    """Extract provider publication date if explicitly present without fabricating."""
    if not isinstance(payload, dict):
        return None
    for key in ("publication_date", "published_at", "filing_date", "release_date"):
        val = payload.get(key)
        if isinstance(val, str) and len(val) >= 10:
            try:
                return date.fromisoformat(val[:10])
            except ValueError:
                continue
    return None


def _normalize_payload_dict(raw_result: Any) -> dict[str, Any]:
    """Ensure raw JSONB payload stores a dictionary cleanly while preserving original structure."""
    if isinstance(raw_result, dict):
        return raw_result
    return {"raw_data": raw_result}


async def store_raw_data_record(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    actor_user_id: UUID,
    source_id: UUID,
    domain: ProcessingDomain,
    provider_code: str,
    tool_name: str,
    mcp_server_id: UUID | None,
    mcp_tool_id: UUID | None,
    gateway_execution_id: UUID | None,
    evidence_id: UUID | None,
    raw_result: Any,
    original_metadata: dict[str, Any],
    retrieval_timestamp: datetime,
    supersedes_raw_record_id: UUID | None = None,
) -> tuple[RawDataRecord, list[UUID]]:
    """Persist an immutable RawDataRecord; corrections always allocate a new version."""
    payload_dict = _normalize_payload_dict(raw_result)
    content_hash = compute_content_hash(payload_dict)

    version = 1
    if supersedes_raw_record_id is not None:
        prev = await db.scalar(
            select(RawDataRecord).where(
                RawDataRecord.workspace_id == workspace_id,
                RawDataRecord.id == supersedes_raw_record_id,
            )
        )
        if prev is None:
            raise AppException(
                "Superseded raw data record was not found in this workspace",
                status_code=status.HTTP_404_NOT_FOUND,
                code="raw_record_not_found",
            )
        version = int(prev.version) + 1

    # Detect identical historical content while preserving distinct retrieval events.
    existing_same_hash = list(
        (
            await db.scalars(
                select(RawDataRecord.id).where(
                    RawDataRecord.workspace_id == workspace_id,
                    RawDataRecord.content_hash == content_hash,
                )
            )
        ).all()
    )

    safe_meta = redact_payload_metadata(original_metadata)
    utc_retrieved = (
        retrieval_timestamp.astimezone(UTC)
        if retrieval_timestamp.tzinfo is not None
        else retrieval_timestamp.replace(tzinfo=UTC)
    )
    record = RawDataRecord(
        workspace_id=workspace_id,
        source_id=source_id,
        evidence_id=evidence_id,
        mcp_server_id=mcp_server_id,
        mcp_tool_id=mcp_tool_id,
        gateway_execution_id=gateway_execution_id,
        provider_code=provider_code,
        tool_name=tool_name,
        domain=domain.value,
        content_type="application/json",
        content_hash=content_hash,
        payload=payload_dict,
        original_metadata=safe_meta,
        retrieval_timestamp=utc_retrieved,
        publication_date=_extract_publication_date(payload_dict),
        version=version,
        supersedes_raw_record_id=supersedes_raw_record_id,
        processing_status="stored",
        created_by=actor_user_id,
        created_at=datetime.now(tz=UTC),
    )
    db.add(record)
    await db.flush()
    return record, existing_same_hash
