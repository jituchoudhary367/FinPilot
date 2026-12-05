"""Workspace-scoped company repository."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.company import Company
from app.repositories.base import apply_exact_filters, paginate_scalars


class CompanyRepository:
    """Persistence operations for workspace-scoped company entities."""

    async def get_in_workspace(
        self, db: AsyncSession, *, workspace_id: UUID, company_id: UUID
    ) -> Company | None:
        return await db.scalar(
            select(Company).where(Company.workspace_id == workspace_id, Company.id == company_id)
        )

    async def list_in_workspace(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        sector: str | None = None,
        country: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Company], int]:
        stmt = (
            select(Company).where(Company.workspace_id == workspace_id).order_by(Company.name.asc())
        )
        stmt = apply_exact_filters(
            stmt,
            [
                Company.sector == sector.upper() if sector else None,
                Company.country == country.upper() if country else None,
                Company.name.ilike(f"%{search.strip()}%") if search and search.strip() else None,
            ],
        )
        return await paginate_scalars(db, stmt, limit=limit, offset=offset)

    async def create(self, db: AsyncSession, company: Company) -> Company:
        db.add(company)
        await db.flush()
        return company

    async def delete(self, db: AsyncSession, company: Company) -> None:
        await db.delete(company)
        await db.flush()
