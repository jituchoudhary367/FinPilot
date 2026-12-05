"""Layer C: Reporting period integrity, fiscal consistency, and duplicate/overlap checks."""

from app.core.processing_types import ProcessingDomain
from app.core.reference_data import ReportingPeriodType
from app.schemas.processing import NormalizedFinancialObservation, ValidationIssue


def validate_period_integrity(
    obs: NormalizedFinancialObservation,
    *,
    seen_keys: set[tuple[str, str, str, str]],
) -> tuple[list[str], list[ValidationIssue]]:
    """Validate reporting dates, fiscal consistency, YTD guards, and duplicates."""
    rules: list[str] = ["period.date_bounds", "period.duplicate_check"]
    issues: list[ValidationIssue] = []

    if obs.domain in (ProcessingDomain.SEC_FINANCIALS, ProcessingDomain.FINANCIAL_STATEMENTS):
        if obs.period_start is None or obs.period_end is None:
            issues.append(
                ValidationIssue(
                    rule="period.date_bounds",
                    severity="error",
                    field="period_start",
                    message="Financial observation requires explicit period_start and period_end",
                )
            )
        elif obs.period_start > obs.period_end:
            issues.append(
                ValidationIssue(
                    rule="period.date_bounds",
                    severity="error",
                    field="period_start",
                    message=(
                        f"period_start ({obs.period_start}) follows period_end ({obs.period_end})"
                    ),
                )
            )
        else:
            duration_days = (obs.period_end - obs.period_start).days + 1
            if (
                obs.reporting_period_type == ReportingPeriodType.QUARTERLY.value
                and duration_days > 110
            ):
                issues.append(
                    ValidationIssue(
                        rule="period.cadence_duration",
                        severity="error",
                        field="reporting_period_type",
                        message=(
                            f"Quarterly period span ({duration_days} days) exceeds quarterly "
                            "bounds; cannot classify YTD/annual span as quarterly"
                        ),
                    )
                )
            elif (
                obs.reporting_period_type == ReportingPeriodType.ANNUAL.value
                and duration_days < 300
            ):
                issues.append(
                    ValidationIssue(
                        rule="period.cadence_duration",
                        severity="warning",
                        field="reporting_period_type",
                        message=(
                            f"Annual period span ({duration_days} days) is shorter than "
                            "typical fiscal year"
                        ),
                    )
                )
            rules.append("period.cadence_duration")

        if obs.fiscal_year is None:
            issues.append(
                ValidationIssue(
                    rule="period.fiscal_year_required",
                    severity="error",
                    field="fiscal_year",
                    message=("fiscal_year must be explicitly present (never inferred from dates)"),
                )
            )
        rules.append("period.fiscal_year_required")

        if obs.is_ytd:
            issues.append(
                ValidationIssue(
                    rule="period.ytd_disambiguation",
                    severity="review",
                    field="fiscal_period",
                    message=(
                        "YTD observation flagged for review; cannot mix with standalone quarters"
                    ),
                )
            )
            rules.append("period.ytd_disambiguation")

        if obs.reporting_period_type == ReportingPeriodType.TTM.value and not obs.methodology_notes:
            issues.append(
                ValidationIssue(
                    rule="period.ttm_methodology",
                    severity="error",
                    field="methodology_notes",
                    message="TTM observations require documented derivation methodology_notes",
                )
            )
            rules.append("period.ttm_methodology")

        if obs.publication_date is None:
            issues.append(
                ValidationIssue(
                    rule="period.publication_date",
                    severity="error",
                    field="publication_date",
                    message="Financial observation requires explicit publication_date",
                )
            )
        elif obs.filing_date and obs.period_end and obs.filing_date < obs.period_end:
            issues.append(
                ValidationIssue(
                    rule="period.publication_plausibility",
                    severity="warning",
                    field="filing_date",
                    message=(
                        f"filing_date ({obs.filing_date}) precedes period_end ({obs.period_end})"
                    ),
                )
            )
        rules.append("period.publication_plausibility")

        code = (
            obs.metric_mapping.canonical_metric_code or obs.metric_mapping.original_label
            if obs.metric_mapping
            else "unknown"
        )
        dedup_key = (
            code,
            str(obs.reporting_period_type or ""),
            str(obs.period_start or ""),
            str(obs.period_end or ""),
        )
        if dedup_key in seen_keys:
            issues.append(
                ValidationIssue(
                    rule="period.duplicate_check",
                    severity="warning",
                    field="period_end",
                    message=(
                        f"Duplicate observation for {code} [{obs.period_start}..{obs.period_end}]"
                    ),
                )
            )
        else:
            seen_keys.add(dedup_key)

    elif obs.domain == ProcessingDomain.MARKET_DATA and obs.observation_timestamp is not None:
        key = (
            obs.ticker or "",
            obs.frequency or "",
            obs.observation_timestamp.isoformat(),
            "",
        )
        if key in seen_keys:
            issues.append(
                ValidationIssue(
                    rule="period.duplicate_check",
                    severity="warning",
                    field="observation_timestamp",
                    message=f"Duplicate market observation timestamp for {obs.ticker}",
                )
            )
        else:
            seen_keys.add(key)

    elif (
        obs.domain == ProcessingDomain.ECONOMIC_DATA
        and obs.period_start
        and obs.period_end
        and obs.period_start > obs.period_end
    ):
        issues.append(
            ValidationIssue(
                rule="period.date_bounds",
                severity="error",
                field="period_start",
                message="Economic observation period_start follows period_end",
            )
        )

    return rules, issues
