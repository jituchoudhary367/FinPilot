"""Source registry, evidence provenance, and ingestion metadata endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    WorkspaceContext,
    get_auth_context,
    require_header_workspace_permission,
)
from app.core.permissions import Permission
from app.core.reference_data import (
    EvidenceEntityType,
    EvidenceType,
    EvidenceValidationStatus,
    IngestionDataType,
    IngestionStatus,
    SourceType,
    TrustTier,
)
from app.db.session import get_db_session
from app.models.evidence import EvidenceRecord
from app.models.ingestion_record import IngestionRecord
from app.models.source import Source
from app.schemas.common import PaginatedResponse
from app.schemas.evidence import (
    EvidenceCreateRequest,
    EvidenceResponse,
    EvidenceValidateRequest,
)
from app.schemas.ingestion import IngestionRecordCreateRequest, IngestionRecordResponse
from app.schemas.source import SourceCreateRequest, SourceResponse, SourceUpdateRequest
from app.services.evidence_service import (
    create_evidence,
    get_evidence,
    list_evidence,
    validate_evidence,
)
from app.services.source_registry_service import (
    create_ingestion_record,
    create_source,
    get_ingestion_record,
    get_source,
    list_ingestion_records,
    list_sources,
    update_source,
)

provenance_router = APIRouter(tags=["Source Registry, Evidence & Ingestion Metadata"])


def _to_source_response(source: Source) -> SourceResponse:
    return SourceResponse(
        id=source.id,
        name=source.name,
        provider_code=source.provider_code,
        description=source.description,
        source_type=SourceType(source.source_type),
        base_url=source.base_url,
        trust_tier=TrustTier(source.trust_tier),
        jurisdiction=source.jurisdiction,
        documentation_url=source.documentation_url,
        licensing_notes=source.licensing_notes,
        redistribution_notes=source.redistribution_notes,
        is_official_provider=source.is_official_provider,
        is_active=source.is_active,
        created_at=source.created_at,
        updated_at=source.updated_at,
    )


def _to_evidence_response(record: EvidenceRecord) -> EvidenceResponse:
    return EvidenceResponse(
        id=record.id,
        workspace_id=record.workspace_id,
        source_id=record.source_id,
        evidence_type=EvidenceType(record.evidence_type),
        entity_type=EvidenceEntityType(record.entity_type),
        entity_id=record.entity_id,
        external_id=record.external_id,
        title=record.title,
        source_url=record.source_url,
        publication_date=record.publication_date,
        retrieval_timestamp=record.retrieval_timestamp,
        content_hash=record.content_hash,
        content_reference=record.content_reference,
        excerpt=record.excerpt,
        metadata=record.metadata_json,
        validation_status=EvidenceValidationStatus(record.validation_status),
        created_at=record.created_at,
    )


def _to_ingestion_response(record: IngestionRecord) -> IngestionRecordResponse:
    return IngestionRecordResponse(
        id=record.id,
        workspace_id=record.workspace_id,
        source_id=record.source_id,
        data_type=IngestionDataType(record.data_type),
        status=IngestionStatus(record.status),
        started_at=record.started_at,
        completed_at=record.completed_at,
        records_processed=record.records_processed,
        records_failed=record.records_failed,
        error_summary=record.error_summary,
        metadata=record.metadata_json,
        created_by=record.created_by,
        created_at=record.created_at,
    )


@provenance_router.post(
    "/sources",
    response_model=SourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a global data provider source (Owner/Admin)",
)
async def create_source_endpoint(
    payload: SourceCreateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.SOURCE_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> SourceResponse:
    source = await create_source(
        db,
        actor_user_id=ctx.user.id,
        workspace_id=ctx.workspace.id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_source_response(source)


@provenance_router.get(
    "/sources",
    response_model=PaginatedResponse[SourceResponse],
    status_code=status.HTTP_200_OK,
    summary="List global registered data sources",
)
async def list_sources_endpoint(
    trust_tier: TrustTier | None = Query(default=None),
    source_type: SourceType | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[SourceResponse]:
    items, total = await list_sources(
        db,
        trust_tier=trust_tier,
        source_type=source_type,
        is_active=is_active,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_source_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@provenance_router.get(
    "/sources/{source_id}",
    response_model=SourceResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve a registered data source",
)
async def get_source_endpoint(
    source_id: UUID,
    _auth: AuthContext = Depends(get_auth_context),
    db: AsyncSession = Depends(get_db_session),
) -> SourceResponse:
    source = await get_source(db, source_id=source_id)
    return _to_source_response(source)


@provenance_router.patch(
    "/sources/{source_id}",
    response_model=SourceResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a registered data source (Owner/Admin)",
)
async def update_source_endpoint(
    source_id: UUID,
    payload: SourceUpdateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.SOURCE_MANAGE)),
    db: AsyncSession = Depends(get_db_session),
) -> SourceResponse:
    source = await update_source(
        db,
        actor_user_id=ctx.user.id,
        workspace_id=ctx.workspace.id,
        source_id=source_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_source_response(source)


@provenance_router.post(
    "/evidence",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register workspace provenance evidence",
)
async def create_evidence_endpoint(
    payload: EvidenceCreateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> EvidenceResponse:
    record = await create_evidence(
        db,
        workspace_id=ctx.workspace.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_evidence_response(record)


@provenance_router.get(
    "/evidence",
    response_model=PaginatedResponse[EvidenceResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace provenance evidence",
)
async def list_evidence_endpoint(
    source_id: UUID | None = Query(default=None),
    evidence_type: EvidenceType | None = Query(default=None),
    entity_type: EvidenceEntityType | None = Query(default=None),
    entity_id: UUID | None = Query(default=None),
    validation_status: EvidenceValidationStatus | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[EvidenceResponse]:
    items, total = await list_evidence(
        db,
        workspace_id=ctx.workspace.id,
        source_id=source_id,
        evidence_type=evidence_type,
        entity_type=entity_type,
        entity_id=entity_id,
        validation_status=validation_status,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_evidence_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@provenance_router.get(
    "/evidence/{evidence_id}",
    response_model=EvidenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace evidence record",
)
async def get_evidence_endpoint(
    evidence_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> EvidenceResponse:
    record = await get_evidence(db, workspace_id=ctx.workspace.id, evidence_id=evidence_id)
    return _to_evidence_response(record)


@provenance_router.post(
    "/evidence/{evidence_id}/validate",
    response_model=EvidenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify content hash and mark evidence validated",
)
async def validate_evidence_endpoint(
    evidence_id: UUID,
    payload: EvidenceValidateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> EvidenceResponse:
    record = await validate_evidence(
        db,
        workspace_id=ctx.workspace.id,
        actor_user_id=ctx.user.id,
        evidence_id=evidence_id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_evidence_response(record)


@provenance_router.post(
    "/ingestions",
    response_model=IngestionRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record ingestion execution metadata (metadata only)",
)
async def create_ingestion_endpoint(
    payload: IngestionRecordCreateRequest,
    request: Request,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_WRITE)),
    db: AsyncSession = Depends(get_db_session),
) -> IngestionRecordResponse:
    record = await create_ingestion_record(
        db,
        workspace_id=ctx.workspace.id,
        actor_user_id=ctx.user.id,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
    )
    return _to_ingestion_response(record)


@provenance_router.get(
    "/ingestions",
    response_model=PaginatedResponse[IngestionRecordResponse],
    status_code=status.HTTP_200_OK,
    summary="List workspace ingestion metadata records",
)
async def list_ingestions_endpoint(
    source_id: UUID | None = Query(default=None),
    data_type: IngestionDataType | None = Query(default=None),
    status_filter: IngestionStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> PaginatedResponse[IngestionRecordResponse]:
    items, total = await list_ingestion_records(
        db,
        workspace_id=ctx.workspace.id,
        source_id=source_id,
        data_type=data_type,
        status_filter=status_filter,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(
        items=[_to_ingestion_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@provenance_router.get(
    "/ingestions/{ingestion_id}",
    response_model=IngestionRecordResponse,
    status_code=status.HTTP_200_OK,
    summary="Get workspace ingestion metadata record",
)
async def get_ingestion_endpoint(
    ingestion_id: UUID,
    ctx: WorkspaceContext = Depends(require_header_workspace_permission(Permission.RESOURCE_READ)),
    db: AsyncSession = Depends(get_db_session),
) -> IngestionRecordResponse:
    record = await get_ingestion_record(
        db, workspace_id=ctx.workspace.id, ingestion_id=ingestion_id
    )
    return _to_ingestion_response(record)
