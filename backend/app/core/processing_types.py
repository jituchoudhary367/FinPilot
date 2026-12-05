"""Controlled enums for Phase 5 Financial Data Processing Engine."""

from enum import StrEnum


class ProcessingStatus(StrEnum):
    """Lifecycle states for a financial data processing run."""

    RECEIVED = "received"
    STORED = "stored"
    EXTRACTING = "extracting"
    EXTRACTED = "extracted"
    NORMALIZING = "normalizing"
    NORMALIZED = "normalized"
    VALIDATING = "validating"
    VALIDATED = "validated"
    REQUIRES_REVIEW = "requires_review"
    FAILED = "failed"


class ProcessingStageStatus(StrEnum):
    """Execution states for individual processing pipeline stages."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ProcessingDomain(StrEnum):
    """Supported financial data processing domains."""

    SEC_FINANCIALS = "sec_financials"
    FINANCIAL_STATEMENTS = "financial_statements"
    MARKET_DATA = "market_data"
    ECONOMIC_DATA = "economic_data"


class ValidationOutcomeStatus(StrEnum):
    """Strict data quality validation outcome states."""

    PENDING = "pending"
    VALID = "valid"
    VALID_WITH_WARNINGS = "valid_with_warnings"
    INVALID = "invalid"
    REQUIRES_REVIEW = "requires_review"


class MappingClassificationStatus(StrEnum):
    """Classification confidence states for canonical financial metric mappings."""

    EXACT = "exact"
    SYNONYM = "synonym"
    EXTENSION = "extension"
    AMBIGUOUS = "ambiguous"
    UNMAPPED = "unmapped"


class ReconciliationConflictStatus(StrEnum):
    """Reconciliation comparison outcome statuses."""

    NO_CONFLICT = "no_conflict"
    RESOLVED = "resolved"
    RESTATED = "restated"
    UNRESOLVED_CONFLICT = "unresolved_conflict"
    INCOMPATIBLE_COMPARISON = "incompatible_comparison"


class CalculationStatus(StrEnum):
    """Deterministic calculation result states."""

    VALID = "valid"
    UNAVAILABLE = "unavailable"
    INVALID_INPUT = "invalid_input"
    ZERO_DENOMINATOR = "zero_denominator"
    INCOMPATIBLE_PERIODS = "incompatible_periods"
    INCOMPATIBLE_UNITS = "incompatible_units"
    CURRENCY_MISMATCH = "currency_mismatch"
