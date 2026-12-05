"""Shared cross-entity, reference-data, and provenance validation helpers."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.models.evidence import EvidenceRecord
from app.models.reference import (
    ReferenceCountry,
    ReferenceCurrency,
    ReferenceExchange,
    ReferenceIndustry,
    ReferenceSector,
)
from app.models.source import Source


async def require_source(
    db: AsyncSession, source_id: UUID, *, require_active: bool = True
) -> Source:
    """Verify source exists in the global source registry and is active when required."""
    source = await db.scalar(select(Source).where(Source.id == source_id))
    if source is None:
        raise AppException(
            "Referenced data source was not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="source_not_found",
        )
    if require_active and not source.is_active:
        raise AppException(
            "Referenced data source is inactive",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="source_inactive",
        )
    return source


async def require_workspace_evidence(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    evidence_id: UUID | None,
) -> EvidenceRecord | None:
    """Verify optional evidence reference belongs to the active workspace."""
    if evidence_id is None:
        return None
    evidence = await db.scalar(
        select(EvidenceRecord).where(
            EvidenceRecord.workspace_id == workspace_id,
            EvidenceRecord.id == evidence_id,
        )
    )
    if evidence is None:
        raise AppException(
            "Referenced evidence record was not found in this workspace",
            status_code=status.HTTP_404_NOT_FOUND,
            code="evidence_not_found",
        )
    return evidence


async def validate_reference_codes(
    db: AsyncSession,
    *,
    currency: str | None = None,
    country: str | None = None,
    exchange: str | None = None,
    sector: str | None = None,
    industry: str | None = None,
) -> None:
    """Validate controlled reference codes against global reference lookup tables."""
    checks: list[tuple[str, type[object], str | None]] = [
        ("currency", ReferenceCurrency, currency),
        ("country", ReferenceCountry, country),
        ("exchange", ReferenceExchange, exchange),
        ("sector", ReferenceSector, sector),
        ("industry", ReferenceIndustry, industry),
    ]
    for field_name, model_cls, code in checks:
        if code is None:
            continue
        exists = await db.scalar(
            select(model_cls.code).where(model_cls.code == code)  # type: ignore[attr-defined]
        )
        if exists is None:
            raise AppException(
                f"Unsupported reference {field_name} code: '{code}'",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code=f"invalid_{field_name}_code",
            )


@asynccontextmanager
async def handle_db_conflicts(
    db: AsyncSession,
    *,
    conflict_message: str,
    conflict_code: str,
) -> AsyncIterator[None]:
    """Catch IntegrityError during flush or commit and translate it into HTTP 409."""
    try:
        yield
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise AppException(
            conflict_message,
            status_code=status.HTTP_409_CONFLICT,
            code=conflict_code,
        ) from exc
