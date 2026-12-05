"""Workspace-scoped company and security endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import WorkspaceContext, require_header_workspace_permission
from app.core.permissions import Permission
from app.core.reference_data import SecurityStatus, SecurityType
from app.db.session import get_db_session
from app.models.company import Company
from app.models.security import Security
from app.schemas.auth import MessageResponse
from app.schemas.common import PaginatedResponse
from app.schemas.company import CompanyCreateRequest, CompanyResponse, CompanyUpdateRequest
from app.schemas.security import SecurityCreateRequest, SecurityResponse
from app.services.company_service import (
    create_company,
    create_security,
    delete_company,
    get_company,
    get_security,
    list_companies,
    list_securities,
    update_company,
)

companies_router = APIRouter(tags=["Companies & Securities"])


def _to_company_response(company: Company) -> CompanyResponse:
    return CompanyResponse(
        id=company.id,
        workspace_id=company.workspace_id,
        name=company.name,
        legal_name=company.legal_name,
        description=company.description,
        sector=company.sector,
        industry=company.industry,
        country=company.country,
        exchange=company.exchange,
        currency=company.currency,
        website=company.website,
        identifiers=company.identifiers,
        created_at=company.created_at,
        updated_at=company.updated_at,
    )


def _to_security_response(security: Security) -> SecurityResponse:
    return SecurityResponse(
        id=security.id,
        workspace_id=security.workspace_id,
        company_id=security.company_id,
        ticker=security.ticker,
        exchange=security.exchange,
        isin=security.isin,
        currency=security.currency,
        security_type=SecurityType(security.security_type),
        status=SecurityStatus(security.status),
        created_at=security.created_at,
        updated_at=security.updated_at,
    )


@companies_router.post(
    "/companies",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a workspace company",
)
async def create_company_endpoint(
    payload: CompanyCreateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> CompanyResponse:
    company = await create_company(db, workspace_id=ctx.workspace.id, payload=payload)
    return _to_company_response(company)


@companies_router.get(
    "/companies",
    response_model=PaginatedResponse[CompanyResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace companies",
)
async def list_companies_endpoint(
    sector: str | None = Query(default=None),
    country: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[CompanyResponse]:
    items, total = await list_companies(
        db,
        workspace_id=ctx.workspace.id,
        sector=sector,
        country=country,
        search=search,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_company_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@companies_router.get(
    "/companies/{company_id}",
    response_model=CompanyResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace company details",
)
async def get_company_endpoint(
    company_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> CompanyResponse:
    company = await get_company(db, workspace_id=ctx.workspace.id, company_id=company_id)
    return _to_company_response(company)


@companies_router.patch(
    "/companies/{company_id}",
    response_model=CompanyResponse,
    status_code=status.HTTP_200_OK,
    summary="Update workspace company",
)
async def update_company_endpoint(
    company_id: UUID,
    payload: CompanyUpdateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> CompanyResponse:
    company = await update_company(
        db, workspace_id=ctx.workspace.id, company_id=company_id, payload=payload
    )
    return _to_company_response(company)


@companies_router.delete(
    "/companies/{company_id}",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Delete workspace company",
)
async def delete_company_endpoint(
    company_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> MessageResponse:
    await delete_company(db, workspace_id=ctx.workspace.id, company_id=company_id)
    return MessageResponse(message="Company deleted")


@companies_router.post(
    "/securities",
    response_model=SecurityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a workspace security",
)
async def create_security_endpoint(
    payload: SecurityCreateRequest,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> SecurityResponse:
    security = await create_security(db, workspace_id=ctx.workspace.id, payload=payload)
    return _to_security_response(security)


@companies_router.get(
    "/securities",
    response_model=PaginatedResponse[SecurityResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace securities",
)
async def list_securities_endpoint(
    company_id: UUID | None = Query(default=None),
    ticker: str | None = Query(default=None),
    exchange: str | None = Query(default=None),
    security_type: SecurityType | None = Query(default=None),
    status_filter: SecurityStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[SecurityResponse]:
    items, total = await list_securities(
        db,
        workspace_id=ctx.workspace.id,
        company_id=company_id,
        ticker=ticker,
        exchange=exchange,
        security_type=security_type,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_security_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@companies_router.get(
    "/securities/{security_id}",
    response_model=SecurityResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace security details",
)
async def get_security_endpoint(
    security_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> SecurityResponse:
    security = await get_security(db, workspace_id=ctx.workspace.id, security_id=security_id)
    return _to_security_response(security)
