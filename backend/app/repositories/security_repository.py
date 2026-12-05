"""Workspace-scoped tradable security repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reference_data import SecurityStatus, SecurityType
from app.models.security import Security
from app.repositories.base import apply_exact_filters, paginate_scalars


class SecurityRepository:
    """Persistence operations for workspace-scoped securities."""

    async def get_in_workspace(
        self, db: AsyncSession, *, workspace_id: UUID, security_id: UUID
    ) -> Security | None:
        return await db.scalar(
            select(Security).where(
                Security.workspace_id == workspace_id, Security.id == security_id
            )
        )

    async def list_in_workspace(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        company_id: UUID | None = None,
        ticker: str | None = None,
        exchange: str | None = None,
        security_type: SecurityType | None = None,
        status: SecurityStatus | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Security], int]:
        stmt = (
            select(Security)
            .where(Security.workspace_id == workspace_id)
            .order_by(Security.ticker.asc())
        )
        stmt = apply_exact_filters(
            stmt,
            [
                Security.company_id == company_id if company_id else None,
                Security.ticker == ticker.strip().upper() if ticker else None,
                Security.exchange == exchange.strip().upper() if exchange else None,
                Security.security_type == security_type.value if security_type else None,
                Security.status == status.value if status else None,
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create(self, db: AsyncSession, security: Security) -> Security:
        db.add(security)
        await db.flush()
        return security
