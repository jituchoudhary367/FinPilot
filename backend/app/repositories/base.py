"""Shared asynchronous pagination and workspace-scoped query helpers."""

from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession


async def paginate_scalars[ModelT](
    db: AsyncSession,
    stmt: Select[tuple[ModelT]],
    *,
    limit: int,
    offset: int,
) -> tuple[list[ModelT], int]:
    """Execute a paginated scalar query and return (items, total_count)."""
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int((await db.scalar(count_stmt)) or 0)
    paged_stmt = stmt.limit(limit).offset(offset)
    rows = list((await db.scalars(paged_stmt)).all())
    return rows, total


def apply_exact_filters(stmt: Select[Any], conditions: list[Any]) -> Select[Any]:
    """Apply optional SQLAlchemy filter expressions cleanly."""
    for condition in conditions:
        if condition is not None:
            stmt = stmt.where(condition)
    return stmt
