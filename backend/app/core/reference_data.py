"""Controlled reference vocabularies and enums for Phase 3 financial data domains."""

from enum import StrEnum


class SecurityType(StrEnum):
    """Supported tradable instrument classifications."""

    EQUITY = "equity"
    ETF = "etf"
    BOND = "bond"
    ADR = "adr"
    PREFERRED_STOCK = "preferred_stock"
    INDEX = "index"
    OTHER = "other"


class SecurityStatus(StrEnum):
    """Lifecycle status of a security."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    DELISTED = "delisted"


class StatementType(StrEnum):
    """Normalized financial statement types."""

    INCOME_STATEMENT = "income_statement"
    BALANCE_SHEET = "balance_sheet"
    CASH_FLOW_STATEMENT = "cash_flow_statement"


class ReportingPeriodType(StrEnum):
    """Financial reporting period cadences."""

    QUARTERLY = "quarterly"
    HALF_YEARLY = "half_yearly"
    ANNUAL = "annual"
    TTM = "ttm"


class MetricType(StrEnum):
    """Semantic classification of financial metric observations."""

    ABSOLUTE = "absolute"
    PER_SHARE = "per_share"
    PERCENTAGE = "percentage"
    RATIO = "ratio"
    COUNT = "count"
    OTHER = "other"


class MetricUnit(StrEnum):
    """Controlled units for financial and economic observations."""

    CURRENCY = "currency"
    SHARES = "shares"
    PERCENT = "percent"
    RATIO = "ratio"
    BASIS_POINTS = "basis_points"
    UNITS = "units"
    THOUSANDS = "thousands"
    MILLIONS = "millions"
    BILLIONS = "billions"
    INDEX_POINTS = "index_points"


class MarketDataFrequency(StrEnum):
    """Supported market observation frequencies."""

    INTRADAY_1M = "intraday_1m"
    INTRADAY_5M = "intraday_5m"
    INTRADAY_15M = "intraday_15m"
    INTRADAY_1H = "intraday_1h"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class EconomicFrequency(StrEnum):
    """Supported macroeconomic observation frequencies."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    ANNUAL = "annual"


class GeographicScope(StrEnum):
    """Geographic scope for economic indicators."""

    COUNTRY = "country"
    REGIONAL = "regional"
    GLOBAL = "global"
    SUPRANATIONAL = "supranational"


class SourceType(StrEnum):
    """Data source provider classifications."""

    OFFICIAL_REGULATOR = "official_regulator"
    CENTRAL_BANK = "central_bank"
    EXCHANGE = "exchange"
    MULTILATERAL_INSTITUTION = "multilateral_institution"
    MARKET_DATA_PROVIDER = "market_data_provider"
    FINANCIAL_NEWS = "financial_news"
    RESEARCH_PROVIDER = "research_provider"
    COMPANY_DISCLOSURE = "company_disclosure"
    COMMUNITY_ADAPTER = "community_adapter"


class TrustTier(StrEnum):
    """Source reliability classification tiers."""

    TIER_1 = "tier_1"  # Official primary sources
    TIER_2 = "tier_2"  # Reputable financial data providers
    TIER_3 = "tier_3"  # Supplementary sources


class EvidenceType(StrEnum):
    """Supported provenance evidence categories."""

    REGULATORY_FILING = "regulatory_filing"
    FINANCIAL_STATEMENT = "financial_statement"
    MARKET_OBSERVATION = "market_observation"
    ECONOMIC_OBSERVATION = "economic_observation"
    COMPANY_DISCLOSURE = "company_disclosure"
    NEWS_ARTICLE = "news_article"
    OTHER = "other"


class EvidenceEntityType(StrEnum):
    """Target domain entity types supported by the evidence registry."""

    COMPANY = "company"
    SECURITY = "security"
    FINANCIAL_STATEMENT = "financial_statement"
    FINANCIAL_METRIC = "financial_metric"
    MARKET_DATA = "market_data"
    ECONOMIC_INDICATOR = "economic_indicator"
    PORTFOLIO = "portfolio"
    OTHER = "other"


class EvidenceValidationStatus(StrEnum):
    """Provenance verification lifecycle states."""

    UNVERIFIED = "unverified"
    RETRIEVED = "retrieved"
    VALIDATED = "validated"


class IngestionDataType(StrEnum):
    """Data domains tracked by ingestion metadata records."""

    COMPANIES = "companies"
    SECURITIES = "securities"
    FINANCIAL_STATEMENTS = "financial_statements"
    FINANCIAL_METRICS = "financial_metrics"
    MARKET_DATA = "market_data"
    ECONOMIC_INDICATORS = "economic_indicators"
    EVIDENCE = "evidence"
    OTHER = "other"


class IngestionStatus(StrEnum):
    """Execution lifecycle statuses for ingestion metadata."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


# Canonical global reference seeds used strictly for lookup/FK validation tables.
REFERENCE_CURRENCIES: tuple[tuple[str, str], ...] = (
    ("USD", "US Dollar"),
    ("EUR", "Euro"),
    ("GBP", "British Pound Sterling"),
    ("INR", "Indian Rupee"),
    ("JPY", "Japanese Yen"),
    ("CHF", "Swiss Franc"),
    ("CAD", "Canadian Dollar"),
    ("AUD", "Australian Dollar"),
    ("HKD", "Hong Kong Dollar"),
    ("SGD", "Singapore Dollar"),
    ("CNY", "Chinese Yuan Renminbi"),
)

REFERENCE_COUNTRIES: tuple[tuple[str, str], ...] = (
    ("US", "United States"),
    ("IN", "India"),
    ("GB", "United Kingdom"),
    ("DE", "Germany"),
    ("FR", "France"),
    ("JP", "Japan"),
    ("CH", "Switzerland"),
    ("CA", "Canada"),
    ("AU", "Australia"),
    ("SG", "Singapore"),
    ("HK", "Hong Kong"),
    ("CN", "China"),
    ("GLOBAL", "Global / Supranational"),
)

REFERENCE_EXCHANGES: tuple[tuple[str, str, str], ...] = (
    ("NASDAQ", "Nasdaq Stock Market", "US"),
    ("NYSE", "New York Stock Exchange", "US"),
    ("NSE", "National Stock Exchange of India", "IN"),
    ("BSE", "BSE Limited", "IN"),
    ("LSE", "London Stock Exchange", "GB"),
    ("XETRA", "Deutsche Boerse Xetra", "DE"),
    ("EURONEXT", "Euronext", "FR"),
    ("TSE", "Tokyo Stock Exchange", "JP"),
    ("SIX", "SIX Swiss Exchange", "CH"),
    ("TSX", "Toronto Stock Exchange", "CA"),
    ("ASX", "Australian Securities Exchange", "AU"),
    ("SGX", "Singapore Exchange", "SG"),
    ("HKEX", "Hong Kong Exchanges and Clearing", "HK"),
    ("OTC", "Over-The-Counter", "GLOBAL"),
)

REFERENCE_SECTORS: tuple[tuple[str, str], ...] = (
    ("COMMUNICATION_SERVICES", "Communication Services"),
    ("CONSUMER_DISCRETIONARY", "Consumer Discretionary"),
    ("CONSUMER_STAPLES", "Consumer Staples"),
    ("ENERGY", "Energy"),
    ("FINANCIALS", "Financials"),
    ("HEALTH_CARE", "Health Care"),
    ("INDUSTRIALS", "Industrials"),
    ("INFORMATION_TECHNOLOGY", "Information Technology"),
    ("MATERIALS", "Materials"),
    ("REAL_ESTATE", "Real Estate"),
    ("UTILITIES", "Utilities"),
    ("OTHER", "Other"),
)

REFERENCE_INDUSTRIES: tuple[tuple[str, str, str], ...] = (
    ("SOFTWARE", "Software & Cloud Services", "INFORMATION_TECHNOLOGY"),
    ("SEMICONDUCTORS", "Semiconductors & Equipment", "INFORMATION_TECHNOLOGY"),
    ("HARDWARE", "Technology Hardware & Equipment", "INFORMATION_TECHNOLOGY"),
    ("BANKS", "Banking", "FINANCIALS"),
    ("CAPITAL_MARKETS", "Capital Markets & Asset Management", "FINANCIALS"),
    ("INSURANCE", "Insurance", "FINANCIALS"),
    ("PHARMACEUTICALS", "Pharmaceuticals & Biotech", "HEALTH_CARE"),
    ("RETAIL", "Broadline & Specialty Retail", "CONSUMER_DISCRETIONARY"),
    ("AUTOMOBILES", "Automobiles & Components", "CONSUMER_DISCRETIONARY"),
    ("PACKAGED_FOODS", "Food, Beverage & Staples", "CONSUMER_STAPLES"),
    ("OIL_GAS", "Oil, Gas & Consumable Fuels", "ENERGY"),
    ("AEROSPACE_DEFENSE", "Aerospace & Defense", "INDUSTRIALS"),
    ("ELECTRIC_UTILITIES", "Electric & Multi-Utilities", "UTILITIES"),
    ("TELECOM", "Telecommunication Services", "COMMUNICATION_SERVICES"),
    ("REITS", "Real Estate Investment Trusts", "REAL_ESTATE"),
    ("METALS_MINING", "Metals, Chemicals & Mining", "MATERIALS"),
    ("OTHER", "Other Industry", "OTHER"),
)
