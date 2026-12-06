"""Workspace-scoped RLS-aware data loaders for specialized financial research agents."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.calculation_record import CalculationRecord
from app.models.company import Company
from app.models.economic_indicator import EconomicIndicator
from app.models.evidence import EvidenceRecord
from app.models.financial_metric import FinancialMetric
from app.models.financial_statement import FinancialStatement
from app.models.market_data import MarketData
from app.models.portfolio import Portfolio
from app.models.portfolio_holding import PortfolioHolding
from app.models.reconciliation_record import ReconciliationRecord
from app.models.security import Security
from app.models.source import Source


async def load_evidence_map(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    evidence_ids: list[UUID],
) -> dict[UUID, dict[str, Any]]:
    """Load EvidenceRecord and Source trust tier metadata within active workspace."""
    if not evidence_ids:
        return {}
    stmt = (
        select(EvidenceRecord, Source)
        .join(Source, Source.id == EvidenceRecord.source_id)
        .where(
            EvidenceRecord.workspace_id == workspace_id,
            EvidenceRecord.id.in_(set(evidence_ids)),
        )
    )
    rows = (await db.execute(stmt)).all()
    out: dict[UUID, dict[str, Any]] = {}
    for ev, src in rows:
        out[ev.id] = {
            "evidence_id": ev.id,
            "source_id": ev.source_id,
            "provider_code": src.provider_code,
            "source_name": src.name,
            "source_type": src.source_type,
            "trust_tier": src.trust_tier,
            "evidence_type": ev.evidence_type,
            "title": ev.title,
            "publication_date": ev.publication_date.isoformat() if ev.publication_date else None,
            "retrieval_timestamp": ev.retrieval_timestamp.isoformat(),
            "validation_status": ev.validation_status,
            "excerpt": ev.excerpt,
        }
    return out


async def load_company_and_securities(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    company_id: UUID | None,
    tickers: tuple[str, ...] = (),
) -> tuple[Company | None, list[Security]]:
    """Fetch workspace-owned Company and matching Securities."""
    company: Company | None = None
    securities: list[Security] = []
    if company_id is not None:
        company = await db.scalar(
            select(Company).where(
                Company.workspace_id == workspace_id,
                Company.id == company_id,
            )
        )
        if company is not None:
            securities = list(
                (
                    await db.scalars(
                        select(Security).where(
                            Security.workspace_id == workspace_id,
                            Security.company_id == company.id,
                        )
                    )
                ).all()
            )
    elif tickers:
        upper_tickers = [t.upper().strip() for t in tickers if t.strip()]
        securities = list(
            (
                await db.scalars(
                    select(Security).where(
                        Security.workspace_id == workspace_id,
                        Security.ticker.in_(upper_tickers),
                    )
                )
            ).all()
        )
        if securities:
            company = await db.scalar(
                select(Company).where(
                    Company.workspace_id == workspace_id,
                    Company.id == securities[0].company_id,
                )
            )
    return company, securities


async def load_financial_bundle(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    company_id: UUID | None,
) -> dict[str, Any]:
    """Fetch Phase 3/5 statements, metrics, calculations, and reconciliations for a company."""
    stmt_q = select(FinancialStatement).where(FinancialStatement.workspace_id == workspace_id)
    met_q = select(FinancialMetric).where(FinancialMetric.workspace_id == workspace_id)
    calc_q = select(CalculationRecord).where(CalculationRecord.workspace_id == workspace_id)
    if company_id is not None:
        stmt_q = stmt_q.where(FinancialStatement.company_id == company_id)
        met_q = met_q.where(FinancialMetric.company_id == company_id)
        calc_q = calc_q.where(CalculationRecord.company_id == company_id)

    statements = list(
        (await db.scalars(stmt_q.order_by(FinancialStatement.period_end.desc()))).all()
    )
    metrics = list((await db.scalars(met_q.order_by(FinancialMetric.period_end.desc()))).all())
    calculations = list(
        (await db.scalars(calc_q.order_by(CalculationRecord.created_at.desc()))).all()
    )
    reconciliations = list(
        (
            await db.scalars(
                select(ReconciliationRecord).where(
                    ReconciliationRecord.workspace_id == workspace_id
                )
            )
        ).all()
    )
    return {
        "statements": statements,
        "metrics": metrics,
        "calculations": calculations,
        "reconciliations": reconciliations,
    }


async def load_market_bars(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    security_ids: list[UUID],
) -> list[MarketData]:
    """Fetch chronological OHLCV MarketData bars for target workspace securities."""
    if not security_ids:
        return []
    return list(
        (
            await db.scalars(
                select(MarketData)
                .where(
                    MarketData.workspace_id == workspace_id,
                    MarketData.security_id.in_(set(security_ids)),
                )
                .order_by(MarketData.observation_timestamp.asc())
            )
        ).all()
    )


async def load_economic_indicators(
    db: AsyncSession,
    *,
    workspace_id: UUID,
) -> list[EconomicIndicator]:
    """Fetch workspace-scoped EconomicIndicator observations preserving revision history."""
    return list(
        (
            await db.scalars(
                select(EconomicIndicator)
                .where(EconomicIndicator.workspace_id == workspace_id)
                .order_by(
                    EconomicIndicator.indicator_code.asc(),
                    EconomicIndicator.observation_period.asc(),
                    EconomicIndicator.revision_number.asc(),
                )
            )
        ).all()
    )


async def load_portfolio_bundle(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    portfolio_id: UUID,
) -> dict[str, Any] | None:
    """Fetch authorized workspace Portfolio, Holdings, Securities, and MarketData series."""
    portfolio = await db.scalar(
        select(Portfolio).where(
            Portfolio.workspace_id == workspace_id,
            Portfolio.id == portfolio_id,
        )
    )
    if portfolio is None:
        return None
    holdings = list(
        (
            await db.scalars(
                select(PortfolioHolding).where(
                    PortfolioHolding.workspace_id == workspace_id,
                    PortfolioHolding.portfolio_id == portfolio.id,
                )
            )
        ).all()
    )
    sec_ids = [h.security_id for h in holdings]
    securities: dict[UUID, Security] = {}
    companies: dict[UUID, Company] = {}
    bars: list[MarketData] = []
    if sec_ids:
        sec_rows = list(
            (
                await db.scalars(
                    select(Security).where(
                        Security.workspace_id == workspace_id,
                        Security.id.in_(set(sec_ids)),
                    )
                )
            ).all()
        )
        securities = {s.id: s for s in sec_rows}
        comp_ids = list({s.company_id for s in sec_rows})
        if comp_ids:
            comp_rows = list(
                (
                    await db.scalars(
                        select(Company).where(
                            Company.workspace_id == workspace_id,
                            Company.id.in_(set(comp_ids)),
                        )
                    )
                ).all()
            )
            companies = {c.id: c for c in comp_rows}
        bars = await load_market_bars(db, workspace_id=workspace_id, security_ids=sec_ids)
    return {
        "portfolio": portfolio,
        "holdings": holdings,
        "securities": securities,
        "companies": companies,
        "market_bars": bars,
    }
