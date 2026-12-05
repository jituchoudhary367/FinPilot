"""Add Phase 3 reference tables, financial data layer, source registry, evidence, and RLS.

Revision ID: 0003_data_layer_source_registry
Revises: 0002_identity_workspace_rls
Create Date: 2026-12-05 16:15:00
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import get_settings
from app.core.reference_data import (
    REFERENCE_COUNTRIES,
    REFERENCE_CURRENCIES,
    REFERENCE_EXCHANGES,
    REFERENCE_INDUSTRIES,
    REFERENCE_SECTORS,
)

# revision identifiers, used by Alembic.
revision: str = "0003_data_layer_source_registry"
down_revision: str | Sequence[str] | None = "0002_identity_workspace_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ROLE_NAME_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

_WORKSPACE_OWNED_TABLES: tuple[str, ...] = (
    "evidence_records",
    "companies",
    "securities",
    "financial_statements",
    "financial_metrics",
    "market_data",
    "economic_indicators",
    "portfolios",
    "portfolio_holdings",
    "ingestion_records",
)

_REFERENCE_TABLES: tuple[str, ...] = (
    "ref_currencies",
    "ref_countries",
    "ref_exchanges",
    "ref_sectors",
    "ref_industries",
)


def _validated_role_name(name: str) -> str:
    if not _ROLE_NAME_RE.match(name):
        raise ValueError(f"Invalid PostgreSQL role identifier: {name!r}")
    return name


def upgrade() -> None:
    """Create Phase 3 reference tables, domain tables, composite FKs, grants, and RLS."""
    # 1. Global Reference Tables
    ref_currencies = op.create_table(
        "ref_currencies",
        sa.Column("code", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_ref_currencies")),
    )
    ref_countries = op.create_table(
        "ref_countries",
        sa.Column("code", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_ref_countries")),
    )
    ref_exchanges = op.create_table(
        "ref_exchanges",
        sa.Column("code", sa.String(length=24), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("country_code", sa.String(length=16), nullable=False),
        sa.ForeignKeyConstraint(
            ["country_code"],
            ["ref_countries.code"],
            name=op.f("fk_ref_exchanges_country_code_ref_countries"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_ref_exchanges")),
    )
    ref_sectors = op.create_table(
        "ref_sectors",
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_ref_sectors")),
    )
    ref_industries = op.create_table(
        "ref_industries",
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("sector_code", sa.String(length=48), nullable=False),
        sa.ForeignKeyConstraint(
            ["sector_code"],
            ["ref_sectors.code"],
            name=op.f("fk_ref_industries_sector_code_ref_sectors"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_ref_industries")),
    )

    op.bulk_insert(
        ref_currencies,
        [{"code": code, "name": name} for code, name in REFERENCE_CURRENCIES],
    )
    op.bulk_insert(
        ref_countries,
        [{"code": code, "name": name} for code, name in REFERENCE_COUNTRIES],
    )
    op.bulk_insert(
        ref_exchanges,
        [
            {"code": code, "name": name, "country_code": country_code}
            for code, name, country_code in REFERENCE_EXCHANGES
        ],
    )
    op.bulk_insert(
        ref_sectors,
        [{"code": code, "name": name} for code, name in REFERENCE_SECTORS],
    )
    op.bulk_insert(
        ref_industries,
        [
            {"code": code, "name": name, "sector_code": sector_code}
            for code, name, sector_code in REFERENCE_INDUSTRIES
        ],
    )

    # 2. Global Source Registry
    op.create_table(
        "sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("provider_code", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("base_url", sa.String(length=512), nullable=True),
        sa.Column("trust_tier", sa.String(length=20), nullable=False),
        sa.Column("jurisdiction", sa.String(length=64), nullable=True),
        sa.Column("documentation_url", sa.String(length=512), nullable=True),
        sa.Column("licensing_notes", sa.Text(), nullable=True),
        sa.Column("redistribution_notes", sa.Text(), nullable=True),
        sa.Column(
            "is_official_provider",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source_type IN ('official_regulator', 'central_bank', 'exchange', "
            "'multilateral_institution', 'market_data_provider', 'financial_news', "
            "'research_provider', 'company_disclosure', 'community_adapter')",
            name=op.f("ck_sources_valid_source_type"),
        ),
        sa.CheckConstraint(
            "trust_tier IN ('tier_1', 'tier_2', 'tier_3')",
            name=op.f("ck_sources_valid_trust_tier"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_sources_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sources")),
    )
    op.create_index(op.f("ix_sources_provider_code"), "sources", ["provider_code"], unique=True)
    op.create_index(op.f("ix_sources_source_type"), "sources", ["source_type"], unique=False)
    op.create_index(op.f("ix_sources_trust_tier"), "sources", ["trust_tier"], unique=False)

    # 3. Evidence and Provenance Registry
    op.create_table(
        "evidence_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_type", sa.String(length=40), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("external_id", sa.String(length=160), nullable=True),
        sa.Column("title", sa.String(length=300), nullable=True),
        sa.Column("source_url", sa.String(length=1024), nullable=True),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("retrieval_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=128), nullable=True),
        sa.Column("content_reference", sa.String(length=512), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "validation_status",
            sa.String(length=24),
            server_default=sa.text("'retrieved'"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "evidence_type IN ('regulatory_filing', 'financial_statement', "
            "'market_observation', 'economic_observation', 'company_disclosure', "
            "'news_article', 'other')",
            name=op.f("ck_evidence_records_valid_evidence_type"),
        ),
        sa.CheckConstraint(
            "entity_type IN ('company', 'security', 'financial_statement', "
            "'financial_metric', 'market_data', 'economic_indicator', 'portfolio', 'other')",
            name=op.f("ck_evidence_records_valid_entity_type"),
        ),
        sa.CheckConstraint(
            "validation_status IN ('unverified', 'retrieved', 'validated')",
            name=op.f("ck_evidence_records_valid_validation_status"),
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_evidence_records_source_id_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_evidence_records_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evidence_records")),
        sa.UniqueConstraint("workspace_id", "id", name="uq_evidence_records_ws_id"),
    )
    op.create_index(
        op.f("ix_evidence_records_content_hash"), "evidence_records", ["content_hash"], unique=False
    )
    op.create_index(
        op.f("ix_evidence_records_entity_id"), "evidence_records", ["entity_id"], unique=False
    )
    op.create_index(
        op.f("ix_evidence_records_entity_type"), "evidence_records", ["entity_type"], unique=False
    )
    op.create_index(
        op.f("ix_evidence_records_evidence_type"),
        "evidence_records",
        ["evidence_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_evidence_records_source_id"), "evidence_records", ["source_id"], unique=False
    )
    op.create_index(
        op.f("ix_evidence_records_workspace_id"),
        "evidence_records",
        ["workspace_id"],
        unique=False,
    )

    # 4. Companies
    op.create_table(
        "companies",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("legal_name", sa.String(length=240), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sector", sa.String(length=48), nullable=False),
        sa.Column("industry", sa.String(length=48), nullable=False),
        sa.Column("country", sa.String(length=16), nullable=False),
        sa.Column("exchange", sa.String(length=24), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("website", sa.String(length=512), nullable=True),
        sa.Column(
            "identifiers",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["country"],
            ["ref_countries.code"],
            name=op.f("fk_companies_country_ref_countries"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["ref_currencies.code"],
            name=op.f("fk_companies_currency_ref_currencies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["exchange"],
            ["ref_exchanges.code"],
            name=op.f("fk_companies_exchange_ref_exchanges"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["industry"],
            ["ref_industries.code"],
            name=op.f("fk_companies_industry_ref_industries"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["sector"],
            ["ref_sectors.code"],
            name=op.f("fk_companies_sector_ref_sectors"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_companies_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_companies")),
        sa.UniqueConstraint("workspace_id", "id", name="uq_companies_ws_id"),
        sa.UniqueConstraint("workspace_id", "name", "country", name="uq_companies_ws_name_country"),
    )
    op.create_index(op.f("ix_companies_country"), "companies", ["country"], unique=False)
    op.create_index(op.f("ix_companies_industry"), "companies", ["industry"], unique=False)
    op.create_index(op.f("ix_companies_name"), "companies", ["name"], unique=False)
    op.create_index(op.f("ix_companies_sector"), "companies", ["sector"], unique=False)
    op.create_index(op.f("ix_companies_workspace_id"), "companies", ["workspace_id"], unique=False)

    # 5. Securities
    op.create_table(
        "securities",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ticker", sa.String(length=32), nullable=False),
        sa.Column("exchange", sa.String(length=24), nullable=False),
        sa.Column("isin", sa.String(length=12), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("security_type", sa.String(length=32), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default=sa.text("'active'"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "security_type IN ("
            "'equity', 'etf', 'bond', 'adr', 'preferred_stock', 'index', 'other'"
            ")",
            name=op.f("ck_securities_valid_security_type"),
        ),
        sa.CheckConstraint(
            "status IN ('active', 'suspended', 'delisted')",
            name=op.f("ck_securities_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["ref_currencies.code"],
            name=op.f("fk_securities_currency_ref_currencies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["exchange"],
            ["ref_exchanges.code"],
            name=op.f("fk_securities_exchange_ref_exchanges"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_securities_ws_company",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_securities_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_securities")),
        sa.UniqueConstraint("workspace_id", "id", name="uq_securities_ws_id"),
        sa.UniqueConstraint(
            "workspace_id", "ticker", "exchange", name="uq_securities_ws_ticker_exchange"
        ),
    )
    op.create_index(op.f("ix_securities_company_id"), "securities", ["company_id"], unique=False)
    op.create_index(op.f("ix_securities_ticker"), "securities", ["ticker"], unique=False)
    op.create_index(
        op.f("ix_securities_workspace_id"), "securities", ["workspace_id"], unique=False
    )
    op.create_index(
        "ix_securities_ws_isin_unique",
        "securities",
        ["workspace_id", "isin"],
        unique=True,
        postgresql_where=sa.text("isin IS NOT NULL"),
    )

    # 6. Financial Statements
    op.create_table(
        "financial_statements",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("statement_type", sa.String(length=32), nullable=False),
        sa.Column("reporting_period_type", sa.String(length=24), nullable=False),
        sa.Column("fiscal_year", sa.Integer(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("publication_date", sa.Date(), nullable=False),
        sa.Column("filing_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("reporting_standard", sa.String(length=40), nullable=True),
        sa.Column("methodology_notes", sa.Text(), nullable=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "fiscal_year >= 1900 AND fiscal_year <= 2100",
            name=op.f("ck_financial_statements_valid_fiscal_year"),
        ),
        sa.CheckConstraint(
            "period_start <= period_end",
            name=op.f("ck_financial_statements_valid_period_bounds"),
        ),
        sa.CheckConstraint(
            "reporting_period_type <> 'ttm' OR methodology_notes IS NOT NULL",
            name=op.f("ck_financial_statements_ttm_requires_methodology"),
        ),
        sa.CheckConstraint(
            "reporting_period_type IN ('quarterly', 'half_yearly', 'annual', 'ttm')",
            name=op.f("ck_financial_statements_valid_reporting_period_type"),
        ),
        sa.CheckConstraint(
            "statement_type IN ('income_statement', 'balance_sheet', 'cash_flow_statement')",
            name=op.f("ck_financial_statements_valid_statement_type"),
        ),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["ref_currencies.code"],
            name=op.f("fk_financial_statements_currency_ref_currencies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_financial_statements_source_id_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_financial_statements_ws_company",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_financial_statements_ws_evidence",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_financial_statements_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_statements")),
        sa.UniqueConstraint("workspace_id", "id", name="uq_financial_statements_ws_id"),
        sa.UniqueConstraint(
            "workspace_id",
            "company_id",
            "statement_type",
            "reporting_period_type",
            "fiscal_year",
            "period_start",
            "period_end",
            "source_id",
            name="uq_financial_statements_identity",
        ),
    )
    op.create_index(
        op.f("ix_financial_statements_company_id"),
        "financial_statements",
        ["company_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_statements_evidence_id"),
        "financial_statements",
        ["evidence_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_statements_fiscal_year"),
        "financial_statements",
        ["fiscal_year"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_statements_period_end"),
        "financial_statements",
        ["period_end"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_statements_reporting_period_type"),
        "financial_statements",
        ["reporting_period_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_statements_source_id"),
        "financial_statements",
        ["source_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_statements_statement_type"),
        "financial_statements",
        ["statement_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_statements_workspace_id"),
        "financial_statements",
        ["workspace_id"],
        unique=False,
    )

    # 7. Financial Metrics
    op.create_table(
        "financial_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("statement_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("metric_code", sa.String(length=80), nullable=False),
        sa.Column("metric_name", sa.String(length=160), nullable=False),
        sa.Column("metric_type", sa.String(length=24), nullable=False),
        sa.Column("value", sa.Numeric(precision=24, scale=6), nullable=False),
        sa.Column("original_value", sa.Numeric(precision=24, scale=6), nullable=True),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("reporting_period_type", sa.String(length=24), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "metric_type IN ('absolute', 'per_share', 'percentage', 'ratio', 'count', 'other')",
            name=op.f("ck_financial_metrics_valid_metric_type"),
        ),
        sa.CheckConstraint(
            "period_start <= period_end",
            name=op.f("ck_financial_metrics_valid_period_bounds"),
        ),
        sa.CheckConstraint(
            "reporting_period_type IN ('quarterly', 'half_yearly', 'annual', 'ttm')",
            name=op.f("ck_financial_metrics_valid_reporting_period_type"),
        ),
        sa.CheckConstraint(
            "unit <> 'currency' OR currency IS NOT NULL",
            name=op.f("ck_financial_metrics_currency_required_for_currency_unit"),
        ),
        sa.CheckConstraint(
            "unit IN ('currency', 'shares', 'percent', 'ratio', "
            "'basis_points', 'units', 'thousands', 'millions', 'billions', 'index_points')",
            name=op.f("ck_financial_metrics_valid_unit"),
        ),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["ref_currencies.code"],
            name=op.f("fk_financial_metrics_currency_ref_currencies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_financial_metrics_source_id_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "company_id"],
            ["companies.workspace_id", "companies.id"],
            name="fk_financial_metrics_ws_company",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_financial_metrics_ws_evidence",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "statement_id"],
            ["financial_statements.workspace_id", "financial_statements.id"],
            name="fk_financial_metrics_ws_statement",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_financial_metrics_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_metrics")),
        sa.UniqueConstraint(
            "workspace_id",
            "company_id",
            "metric_code",
            "reporting_period_type",
            "period_start",
            "period_end",
            "source_id",
            name="uq_financial_metrics_identity",
        ),
    )
    op.create_index(
        op.f("ix_financial_metrics_company_id"), "financial_metrics", ["company_id"], unique=False
    )
    op.create_index(
        op.f("ix_financial_metrics_evidence_id"), "financial_metrics", ["evidence_id"], unique=False
    )
    op.create_index(
        op.f("ix_financial_metrics_metric_code"), "financial_metrics", ["metric_code"], unique=False
    )
    op.create_index(
        op.f("ix_financial_metrics_period_end"), "financial_metrics", ["period_end"], unique=False
    )
    op.create_index(
        op.f("ix_financial_metrics_source_id"), "financial_metrics", ["source_id"], unique=False
    )
    op.create_index(
        op.f("ix_financial_metrics_statement_id"),
        "financial_metrics",
        ["statement_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_financial_metrics_workspace_id"),
        "financial_metrics",
        ["workspace_id"],
        unique=False,
    )

    # 8. Market Data
    op.create_table(
        "market_data",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("security_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("observation_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("open_price", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("high_price", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("low_price", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("close_price", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("adjusted_close", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("volume", sa.Numeric(precision=24, scale=4), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("data_frequency", sa.String(length=20), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "adjusted_close IS NULL OR adjusted_close >= 0",
            name=op.f("ck_market_data_non_negative_adjusted_close"),
        ),
        sa.CheckConstraint(
            "data_frequency IN ('intraday_1m', 'intraday_5m', 'intraday_15m', "
            "'intraday_1h', 'daily', 'weekly', 'monthly')",
            name=op.f("ck_market_data_valid_data_frequency"),
        ),
        sa.CheckConstraint(
            "low_price <= high_price AND low_price <= open_price AND open_price <= high_price "
            "AND low_price <= close_price AND close_price <= high_price",
            name=op.f("ck_market_data_consistent_ohlc_bounds"),
        ),
        sa.CheckConstraint(
            "open_price >= 0 AND high_price >= 0 AND low_price >= 0 AND close_price >= 0",
            name=op.f("ck_market_data_non_negative_prices"),
        ),
        sa.CheckConstraint(
            "volume IS NULL OR volume >= 0",
            name=op.f("ck_market_data_non_negative_volume"),
        ),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["ref_currencies.code"],
            name=op.f("fk_market_data_currency_ref_currencies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_market_data_source_id_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_market_data_ws_evidence",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "security_id"],
            ["securities.workspace_id", "securities.id"],
            name="fk_market_data_ws_security",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_market_data_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_data")),
        sa.UniqueConstraint(
            "workspace_id",
            "security_id",
            "observation_timestamp",
            "data_frequency",
            "source_id",
            name="uq_market_data_identity",
        ),
    )
    op.create_index(
        op.f("ix_market_data_data_frequency"), "market_data", ["data_frequency"], unique=False
    )
    op.create_index(
        op.f("ix_market_data_evidence_id"), "market_data", ["evidence_id"], unique=False
    )
    op.create_index(
        op.f("ix_market_data_observation_timestamp"),
        "market_data",
        ["observation_timestamp"],
        unique=False,
    )
    op.create_index(
        op.f("ix_market_data_security_id"), "market_data", ["security_id"], unique=False
    )
    op.create_index(op.f("ix_market_data_source_id"), "market_data", ["source_id"], unique=False)
    op.create_index(
        op.f("ix_market_data_workspace_id"), "market_data", ["workspace_id"], unique=False
    )

    # 9. Economic Indicators
    op.create_table(
        "economic_indicators",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("indicator_code", sa.String(length=80), nullable=False),
        sa.Column("indicator_name", sa.String(length=180), nullable=False),
        sa.Column("country_code", sa.String(length=16), nullable=True),
        sa.Column("geographic_scope", sa.String(length=24), nullable=False),
        sa.Column("observation_period", sa.String(length=32), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=True),
        sa.Column("period_end", sa.Date(), nullable=True),
        sa.Column("value", sa.Numeric(precision=24, scale=6), nullable=False),
        sa.Column("unit", sa.String(length=24), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=True),
        sa.Column("frequency", sa.String(length=20), nullable=False),
        sa.Column("publication_date", sa.Date(), nullable=True),
        sa.Column("revision_number", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("evidence_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "frequency IN ('daily', 'weekly', 'monthly', 'quarterly', 'annual')",
            name=op.f("ck_economic_indicators_valid_frequency"),
        ),
        sa.CheckConstraint(
            "geographic_scope IN ('country', 'regional', 'global', 'supranational')",
            name=op.f("ck_economic_indicators_valid_geographic_scope"),
        ),
        sa.CheckConstraint(
            "period_start IS NULL OR period_end IS NULL OR period_start <= period_end",
            name=op.f("ck_economic_indicators_valid_period_bounds"),
        ),
        sa.CheckConstraint(
            "revision_number >= 1", name=op.f("ck_economic_indicators_positive_revision")
        ),
        sa.CheckConstraint(
            "unit <> 'currency' OR currency IS NOT NULL",
            name=op.f("ck_economic_indicators_currency_required_for_currency_unit"),
        ),
        sa.CheckConstraint(
            "unit IN ('currency', 'shares', 'percent', 'ratio', "
            "'basis_points', 'units', 'thousands', 'millions', 'billions', 'index_points')",
            name=op.f("ck_economic_indicators_valid_unit"),
        ),
        sa.ForeignKeyConstraint(
            ["country_code"],
            ["ref_countries.code"],
            name=op.f("fk_economic_indicators_country_code_ref_countries"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["ref_currencies.code"],
            name=op.f("fk_economic_indicators_currency_ref_currencies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_economic_indicators_source_id_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "evidence_id"],
            ["evidence_records.workspace_id", "evidence_records.id"],
            name="fk_economic_indicators_ws_evidence",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_economic_indicators_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_economic_indicators")),
        sa.UniqueConstraint(
            "workspace_id",
            "indicator_code",
            "geographic_scope",
            "country_code",
            "observation_period",
            "frequency",
            "revision_number",
            "source_id",
            name="uq_economic_indicators_revision",
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index(
        op.f("ix_economic_indicators_country_code"),
        "economic_indicators",
        ["country_code"],
        unique=False,
    )
    op.create_index(
        op.f("ix_economic_indicators_evidence_id"),
        "economic_indicators",
        ["evidence_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_economic_indicators_frequency"), "economic_indicators", ["frequency"], unique=False
    )
    op.create_index(
        op.f("ix_economic_indicators_indicator_code"),
        "economic_indicators",
        ["indicator_code"],
        unique=False,
    )
    op.create_index(
        op.f("ix_economic_indicators_observation_period"),
        "economic_indicators",
        ["observation_period"],
        unique=False,
    )
    op.create_index(
        op.f("ix_economic_indicators_source_id"),
        "economic_indicators",
        ["source_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_economic_indicators_workspace_id"),
        "economic_indicators",
        ["workspace_id"],
        unique=False,
    )

    # 10. Portfolios & Holdings
    op.create_table(
        "portfolios",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("base_currency", sa.String(length=10), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["base_currency"],
            ["ref_currencies.code"],
            name=op.f("fk_portfolios_base_currency_ref_currencies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_portfolios_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_portfolios_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolios")),
        sa.UniqueConstraint("workspace_id", "id", name="uq_portfolios_ws_id"),
        sa.UniqueConstraint("workspace_id", "name", name="uq_portfolios_ws_name"),
    )
    op.create_index(op.f("ix_portfolios_created_by"), "portfolios", ["created_by"], unique=False)
    op.create_index(
        op.f("ix_portfolios_workspace_id"), "portfolios", ["workspace_id"], unique=False
    )

    op.create_table(
        "portfolio_holdings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("portfolio_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("security_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=24, scale=8), nullable=False),
        sa.Column("average_purchase_price", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("acquisition_date", sa.Date(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "average_purchase_price IS NULL OR average_purchase_price >= 0",
            name=op.f("ck_portfolio_holdings_non_negative_avg_price"),
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_portfolio_holdings_positive_quantity")),
        sa.ForeignKeyConstraint(
            ["currency"],
            ["ref_currencies.code"],
            name=op.f("fk_portfolio_holdings_currency_ref_currencies"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "portfolio_id"],
            ["portfolios.workspace_id", "portfolios.id"],
            name="fk_portfolio_holdings_ws_portfolio",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "security_id"],
            ["securities.workspace_id", "securities.id"],
            name="fk_portfolio_holdings_ws_security",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_portfolio_holdings_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolio_holdings")),
        sa.UniqueConstraint(
            "workspace_id",
            "portfolio_id",
            "security_id",
            name="uq_portfolio_holdings_ws_port_sec",
        ),
    )
    op.create_index(
        op.f("ix_portfolio_holdings_portfolio_id"),
        "portfolio_holdings",
        ["portfolio_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_portfolio_holdings_security_id"),
        "portfolio_holdings",
        ["security_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_portfolio_holdings_workspace_id"),
        "portfolio_holdings",
        ["workspace_id"],
        unique=False,
    )

    # 11. Data Ingestion Metadata
    op.create_table(
        "ingestion_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("data_type", sa.String(length=40), nullable=False),
        sa.Column(
            "status", sa.String(length=32), server_default=sa.text("'pending'"), nullable=False
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_processed", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("records_failed", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "completed_at IS NULL OR completed_at >= started_at",
            name=op.f("ck_ingestion_records_valid_completion_timestamp"),
        ),
        sa.CheckConstraint(
            "data_type IN ('companies', 'securities', 'financial_statements', "
            "'financial_metrics', 'market_data', 'economic_indicators', 'evidence', 'other')",
            name=op.f("ck_ingestion_records_valid_data_type"),
        ),
        sa.CheckConstraint(
            "records_failed >= 0", name=op.f("ck_ingestion_records_non_negative_failed")
        ),
        sa.CheckConstraint(
            "records_processed >= 0", name=op.f("ck_ingestion_records_non_negative_processed")
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'completed', "
            "'partially_completed', 'failed', 'cancelled')",
            name=op.f("ck_ingestion_records_valid_status"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_ingestion_records_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["sources.id"],
            name=op.f("fk_ingestion_records_source_id_sources"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name=op.f("fk_ingestion_records_workspace_id_workspaces"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingestion_records")),
    )
    op.create_index(
        op.f("ix_ingestion_records_created_by"), "ingestion_records", ["created_by"], unique=False
    )
    op.create_index(
        op.f("ix_ingestion_records_data_type"), "ingestion_records", ["data_type"], unique=False
    )
    op.create_index(
        op.f("ix_ingestion_records_source_id"), "ingestion_records", ["source_id"], unique=False
    )
    op.create_index(
        op.f("ix_ingestion_records_status"), "ingestion_records", ["status"], unique=False
    )
    op.create_index(
        op.f("ix_ingestion_records_workspace_id"),
        "ingestion_records",
        ["workspace_id"],
        unique=False,
    )

    # 12. Runtime Non-Superuser Role Grants & Workspace RLS Policies
    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)

    op.execute(f"GRANT SELECT ON {', '.join(_REFERENCE_TABLES)} TO {app_role};")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON sources TO {app_role};")
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON "
        f"{', '.join(_WORKSPACE_OWNED_TABLES)} TO {app_role};"
    )

    ws_predicate = (
        "NULLIF(current_setting('app.current_workspace_id', true), '') IS NOT NULL "
        "AND workspace_id = NULLIF(current_setting('app.current_workspace_id', true), '')::uuid"
    )

    for table in _WORKSPACE_OWNED_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"CREATE POLICY {table}_select_policy ON {table} FOR SELECT USING ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_insert_policy ON {table} FOR INSERT "
            f"WITH CHECK ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_update_policy ON {table} FOR UPDATE "
            f"USING ({ws_predicate}) WITH CHECK ({ws_predicate});"
        )
        op.execute(
            f"CREATE POLICY {table}_delete_policy ON {table} FOR DELETE USING ({ws_predicate});"
        )


def downgrade() -> None:
    """Drop Phase 3 RLS policies, grants, domain tables, and reference tables."""
    for table in _WORKSPACE_OWNED_TABLES:
        for op_name in ("delete", "update", "insert", "select"):
            op.execute(f"DROP POLICY IF EXISTS {table}_{op_name}_policy ON {table};")

    settings = get_settings()
    app_role = _validated_role_name(settings.APP_DB_USER)
    all_tables = (*_WORKSPACE_OWNED_TABLES, "sources", *_REFERENCE_TABLES)
    op.execute(
        f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{app_role}') THEN
                REVOKE ALL PRIVILEGES ON {", ".join(all_tables)} FROM {app_role};
            END IF;
        END
        $$;
        """  # noqa: S608
    )

    op.drop_table("ingestion_records")
    op.drop_table("portfolio_holdings")
    op.drop_table("portfolios")
    op.drop_table("economic_indicators")
    op.drop_table("market_data")
    op.drop_table("financial_metrics")
    op.drop_table("financial_statements")
    op.drop_table("securities")
    op.drop_table("companies")
    op.drop_table("evidence_records")
    op.drop_table("sources")
    op.drop_table("ref_industries")
    op.drop_table("ref_sectors")
    op.drop_table("ref_exchanges")
    op.drop_table("ref_countries")
    op.drop_table("ref_currencies")
