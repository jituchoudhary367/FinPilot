"""Layer A: Structural, reference-code, and required-field schema validation."""

from app.core.processing_types import MappingClassificationStatus, ProcessingDomain
from app.core.reference_data import (
    REFERENCE_COUNTRIES,
    REFERENCE_CURRENCIES,
    EconomicFrequency,
    GeographicScope,
    MarketDataFrequency,
    MetricUnit,
    ReportingPeriodType,
)
from app.schemas.processing import NormalizedFinancialObservation, ValidationIssue

_VALID_CURRENCIES = frozenset(code for code, _ in REFERENCE_CURRENCIES)
_VALID_COUNTRIES = frozenset(code for code, _ in REFERENCE_COUNTRIES)
_VALID_UNITS = frozenset(u.value for u in MetricUnit)
_VALID_PERIOD_TYPES = frozenset(p.value for p in ReportingPeriodType)
_VALID_MARKET_FREQS = frozenset(f.value for f in MarketDataFrequency)
_VALID_ECON_FREQS = frozenset(f.value for f in EconomicFrequency)
_VALID_SCOPES = frozenset(s.value for s in GeographicScope)


def validate_schema(
    obs: NormalizedFinancialObservation,
) -> tuple[list[str], list[ValidationIssue]]:
    """Validate structural completeness, reference codes, units, and required identifiers."""
    rules: list[str] = ["schema.required_fields", "schema.normalization_errors"]
    issues: list[ValidationIssue] = []

    for err in obs.normalization_errors:
        issues.append(
            ValidationIssue(rule="schema.normalization_errors", severity="error", message=err)
        )

    if obs.domain in (ProcessingDomain.SEC_FINANCIALS, ProcessingDomain.FINANCIAL_STATEMENTS):
        if obs.metric_mapping is None:
            issues.append(
                ValidationIssue(
                    rule="schema.required_fields",
                    severity="error",
                    field="metric_mapping",
                    message="Financial observation missing metric mapping metadata",
                )
            )
        else:
            if obs.metric_mapping.classification_status in (
                MappingClassificationStatus.AMBIGUOUS,
                MappingClassificationStatus.UNMAPPED,
                MappingClassificationStatus.EXTENSION,
            ):
                issues.append(
                    ValidationIssue(
                        rule="schema.canonical_mapping_status",
                        severity="review",
                        field="metric_code",
                        message=(
                            f"Metric '{obs.metric_mapping.original_label}' classified as "
                            f"'{obs.metric_mapping.classification_status.value}'; "
                            "requires manual review before downstream promotion"
                        ),
                    )
                )
        rules.append("schema.canonical_mapping_status")

        if obs.normalized_value is None:
            issues.append(
                ValidationIssue(
                    rule="schema.required_fields",
                    severity="error",
                    field="normalized_value",
                    message="Normalized numeric value is missing",
                )
            )
        if not obs.normalized_unit or obs.normalized_unit not in _VALID_UNITS:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_unit",
                    severity="error",
                    field="normalized_unit",
                    message=f"Unsupported normalized_unit: {obs.normalized_unit!r}",
                )
            )
        rules.append("schema.valid_unit")

        if obs.normalized_unit == MetricUnit.CURRENCY.value:
            if not obs.normalized_currency or obs.normalized_currency not in _VALID_CURRENCIES:
                issues.append(
                    ValidationIssue(
                        rule="schema.valid_currency",
                        severity="error",
                        field="normalized_currency",
                        message=(
                            "Invalid or missing currency for monetary metric: "
                            f"{obs.normalized_currency!r}"
                        ),
                    )
                )
        elif obs.normalized_currency and obs.normalized_currency not in _VALID_CURRENCIES:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_currency",
                    severity="error",
                    field="normalized_currency",
                    message=f"Unsupported currency code: {obs.normalized_currency!r}",
                )
            )
        rules.append("schema.valid_currency")

        if not obs.reporting_period_type or obs.reporting_period_type not in _VALID_PERIOD_TYPES:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_reporting_period",
                    severity="error",
                    field="reporting_period_type",
                    message=f"Invalid reporting_period_type: {obs.reporting_period_type!r}",
                )
            )
        rules.append("schema.valid_reporting_period")

    elif obs.domain == ProcessingDomain.MARKET_DATA:
        rules.extend(["schema.valid_currency", "schema.valid_frequency"])
        if not obs.ticker:
            issues.append(
                ValidationIssue(
                    rule="schema.required_fields",
                    severity="error",
                    field="ticker",
                    message="Market observation requires ticker",
                )
            )
        if obs.observation_timestamp is None:
            issues.append(
                ValidationIssue(
                    rule="schema.required_fields",
                    severity="error",
                    field="observation_timestamp",
                    message="Market observation requires observation_timestamp",
                )
            )
        if not obs.normalized_currency or obs.normalized_currency not in _VALID_CURRENCIES:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_currency",
                    severity="error",
                    field="currency",
                    message=f"Unsupported or missing market currency: {obs.normalized_currency!r}",
                )
            )
        if not obs.frequency or obs.frequency not in _VALID_MARKET_FREQS:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_frequency",
                    severity="error",
                    field="frequency",
                    message=f"Unsupported market data_frequency: {obs.frequency!r}",
                )
            )

    elif obs.domain == ProcessingDomain.ECONOMIC_DATA:
        rules.extend(["schema.valid_unit", "schema.valid_frequency", "schema.valid_scope"])
        if not obs.indicator_code:
            issues.append(
                ValidationIssue(
                    rule="schema.required_fields",
                    severity="error",
                    field="indicator_code",
                    message="Economic observation requires indicator_code",
                )
            )
        if not obs.normalized_unit or obs.normalized_unit not in _VALID_UNITS:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_unit",
                    severity="error",
                    field="normalized_unit",
                    message=f"Unsupported economic unit: {obs.normalized_unit!r}",
                )
            )
        if obs.normalized_unit == MetricUnit.CURRENCY.value and (
            not obs.normalized_currency or obs.normalized_currency not in _VALID_CURRENCIES
        ):
            issues.append(
                ValidationIssue(
                    rule="schema.valid_currency",
                    severity="error",
                    field="currency",
                    message="Economic observation with currency unit requires valid currency code",
                )
            )
        if not obs.frequency or obs.frequency not in _VALID_ECON_FREQS:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_frequency",
                    severity="error",
                    field="frequency",
                    message=f"Unsupported economic frequency: {obs.frequency!r}",
                )
            )
        if not obs.geographic_scope or obs.geographic_scope not in _VALID_SCOPES:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_scope",
                    severity="error",
                    field="geographic_scope",
                    message=f"Unsupported geographic_scope: {obs.geographic_scope!r}",
                )
            )
        if obs.country_code and obs.country_code not in _VALID_COUNTRIES:
            issues.append(
                ValidationIssue(
                    rule="schema.valid_country",
                    severity="error",
                    field="country_code",
                    message=f"Unsupported country_code: {obs.country_code!r}",
                )
            )

    return rules, issues
