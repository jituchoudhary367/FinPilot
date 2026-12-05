"""Workspace-scoped company and security domain services."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppException
from app.core.reference_data import SecurityStatus, SecurityType
from app.models.company import Company
from app.models.security import Security
from app.repositories.company_repository import CompanyRepository
from app.repositories.security_repository import SecurityRepository
from app.schemas.company import CompanyCreateRequest, CompanyUpdateRequest
from app.schemas.security import SecurityCreateRequest
from app.services.validation_helpers import (
    handle_db_conflicts,
    validate_reference_codes,
)

_company_repo = CompanyRepository()
_security_repo = SecurityRepository()


async def create_company(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    payload: CompanyCreateRequest,
) -> Company:
    """Create a workspace-scoped company after validating reference vocabularies."""
    await validate_reference_codes(
        db,
        currency=payload.currency,
        country=payload.country,
        exchange=payload.exchange,
        sector=payload.sector,
        industry=payload.industry,
    )

    company = Company(
        workspace_id=workspace_id,
        name=payload.name,
        legal_name=payload.legal_name,
        description=payload.description,
        sector=payload.sector,
        industry=payload.industry,
        country=payload.country,
        exchange=payload.exchange,
        currency=payload.currency,
        website=str(payload.website) if payload.website else None,
        identifiers=payload.identifiers,
    )
    async with handle_db_conflicts(
        db,
        conflict_message="A company with this name and country already exists in this workspace",
        conflict_code="company_duplicate_conflict",
    ):
        await _company_repo.create(db, company)
    return company


async def get_company(db: AsyncSession, *, workspace_id: UUID, company_id: UUID) -> Company:
    """Retrieve a workspace-scoped company or raise 404."""
    company = await _company_repo.get_in_workspace(
        db, workspace_id=workspace_id, company_id=company_id
    )
    if company is None:
        raise AppException(
            "Company not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="company_not_found",
        )
    return company


async def list_companies(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    sector: str | None = None,
    country: str | None = None,
    search: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Company], int]:
    """List workspace-scoped companies with filtering and pagination."""
    return await _company_repo.list_in_workspace(
        db,
        workspace_id=workspace_id,
        sector=sector,
        country=country,
        search=search,
        limit=limit,
        offset=offset,
    )


async def update_company(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    company_id: UUID,
    payload: CompanyUpdateRequest,
) -> Company:
    """Update company metadata within the active workspace."""
    company = await get_company(db, workspace_id=workspace_id, company_id=company_id)
    fields_set = payload.model_fields_set

    await validate_reference_codes(
        db,
        currency=payload.currency if "currency" in fields_set else None,
        country=payload.country if "country" in fields_set else None,
        exchange=payload.exchange if "exchange" in fields_set else None,
        sector=payload.sector if "sector" in fields_set else None,
        industry=payload.industry if "industry" in fields_set else None,
    )

    if "name" in fields_set and payload.name is not None:
        company.name = payload.name.strip()
    if "legal_name" in fields_set:
        company.legal_name = payload.legal_name
    if "description" in fields_set:
        company.description = payload.description
    if "sector" in fields_set and payload.sector is not None:
        company.sector = payload.sector
    if "industry" in fields_set and payload.industry is not None:
        company.industry = payload.industry
    if "country" in fields_set and payload.country is not None:
        company.country = payload.country
    if "exchange" in fields_set and payload.exchange is not None:
        company.exchange = payload.exchange
    if "currency" in fields_set and payload.currency is not None:
        company.currency = payload.currency
    if "website" in fields_set:
        company.website = str(payload.website) if payload.website else None
    if "identifiers" in fields_set and payload.identifiers is not None:
        company.identifiers = payload.identifiers

    company.updated_at = datetime.now(tz=UTC)
    async with handle_db_conflicts(
        db,
        conflict_message="A company with this name and country already exists in this workspace",
        conflict_code="company_duplicate_conflict",
    ):
        await db.flush()
    return company


async def delete_company(db: AsyncSession, *, workspace_id: UUID, company_id: UUID) -> None:
    """Delete a workspace company if no dependent securities or statements reference it."""
    company = await get_company(db, workspace_id=workspace_id, company_id=company_id)
    try:
        await _company_repo.delete(db, company)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise AppException(
            "Company cannot be deleted while referenced by securities or financial records",
            status_code=status.HTTP_409_CONFLICT,
            code="company_in_use",
        ) from exc


async def create_security(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    payload: SecurityCreateRequest,
) -> Security:
    """Create a tradable security linked to a company in the same workspace."""
    await get_company(db, workspace_id=workspace_id, company_id=payload.company_id)
    await validate_reference_codes(
        db,
        exchange=payload.exchange,
        currency=payload.currency,
    )

    security = Security(
        workspace_id=workspace_id,
        company_id=payload.company_id,
        ticker=payload.ticker,
        exchange=payload.exchange,
        isin=payload.isin,
        currency=payload.currency,
        security_type=payload.security_type.value,
        status=payload.status.value,
    )
    async with handle_db_conflicts(
        db,
        conflict_message="Security with this ticker/exchange or ISIN already exists in workspace",
        conflict_code="security_duplicate_conflict",
    ):
        await _security_repo.create(db, security)
    return security


async def get_security(db: AsyncSession, *, workspace_id: UUID, security_id: UUID) -> Security:
    """Retrieve a workspace-scoped security or raise 404."""
    security = await _security_repo.get_in_workspace(
        db, workspace_id=workspace_id, security_id=security_id
    )
    if security is None:
        raise AppException(
            "Security not found",
            status_code=status.HTTP_404_NOT_FOUND,
            code="security_not_found",
        )
    return security


async def list_securities(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    company_id: UUID | None = None,
    ticker: str | None = None,
    exchange: str | None = None,
    security_type: SecurityType | None = None,
    status_filter: SecurityStatus | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[Security], int]:
    """List workspace-scoped securities with filtering and pagination."""
    return await _security_repo.list_in_workspace(
        db,
        workspace_id=workspace_id,
        company_id=company_id,
        ticker=ticker,
        exchange=exchange,
        security_type=security_type,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
