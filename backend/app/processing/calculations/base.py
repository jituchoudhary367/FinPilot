"""Typed inputs, outputs, and compatibility checks for deterministic calculations."""

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from app.core.processing_types import CalculationStatus

DECIMAL_SCALE = Decimal("0.000001")


def quantize_decimal(value: Decimal) -> Decimal:
    """Round Decimal output consistently to 6 decimal places using ROUND_HALF_UP."""
    return value.quantize(DECIMAL_SCALE, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class ObservationInput:
    """Validated numeric input extracted from PostgreSQL FinancialMetric or MarketData."""

    observation_id: UUID
    role: str
    metric_code: str
    value: Decimal
    unit: str
    currency: str | None
    reporting_period_type: str
    period_start: date | None
    period_end: date | None
    observation_timestamp: datetime | None = None


@dataclass
class CalculationResultSpec:
    """Deterministic calculation output prior to database persistence."""

    metric_name: str
    formula: str
    formula_version: str
    status: CalculationStatus
    output_value: Decimal | None = None
    output_unit: str | None = None
    currency: str | None = None
    warnings: list[str] = field(default_factory=list)
    error_message: str | None = None


def check_same_period_and_currency(
    inputs: list[ObservationInput],
) -> tuple[CalculationStatus | None, str | None, str | None]:
    """Ensure comparable financial statement inputs share currency and period bounds."""
    currencies = {item.currency for item in inputs if item.currency is not None}
    if len(currencies) > 1:
        return (
            CalculationStatus.CURRENCY_MISMATCH,
            None,
            f"Incompatible currencies across inputs: {sorted(currencies)}",
        )
    period_types = {item.reporting_period_type for item in inputs}
    if len(period_types) > 1:
        return (
            CalculationStatus.INCOMPATIBLE_PERIODS,
            None,
            f"Incompatible reporting periods across inputs: {sorted(period_types)}",
        )
    bounds = {(item.period_start, item.period_end) for item in inputs}
    if len(bounds) > 1:
        return (
            CalculationStatus.INCOMPATIBLE_PERIODS,
            None,
            f"Inputs cover non-identical period windows: {sorted(str(b) for b in bounds)}",
        )
    units = {item.unit for item in inputs}
    if len(units) > 1:
        return (
            CalculationStatus.INCOMPATIBLE_UNITS,
            None,
            f"Incompatible measurement units across inputs: {sorted(units)}",
        )
    resolved_ccy = next(iter(currencies), None)
    return None, resolved_ccy, None
