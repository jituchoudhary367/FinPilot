"""Deterministic reporting period and fiscal calendar parsers."""

import re
from datetime import date, datetime

from app.core.reference_data import ReportingPeriodType

_QUARTER_RE = re.compile(r"^(?:FY)?(?P<year>\d{4})[-_/ ]?Q(?P<q>[1-4])$", re.IGNORECASE)
_QUARTER_ALT_RE = re.compile(r"^Q(?P<q>[1-4])[-_/ ]?(?:FY)?(?P<year>\d{4})$", re.IGNORECASE)
_YTD_RE = re.compile(
    r"(?:_YTD|\bYTD\b|\b6M\b|\b9M\b|Q[23]_YTD|year[-_ ]to[-_ ]date)", re.IGNORECASE
)
_ANNUAL_RE = re.compile(r"^(?:FY)?(?P<year>\d{4})$", re.IGNORECASE)


def parse_date_strict(value: date | datetime | str | None) -> date | None:
    """Parse an ISO date/datetime value cleanly without guessing invalid dates."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            if len(cleaned) == 10:
                return date.fromisoformat(cleaned)
            return datetime.fromisoformat(cleaned.replace("Z", "+00:00")).date()
        except ValueError:
            return None
    return None


def parse_datetime_utc(value: datetime | str | None) -> datetime | None:
    """Parse timestamp cleanly preserving timezone awareness in UTC."""
    from datetime import UTC

    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            return None
        try:
            dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
            return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            return None
    return None


def parse_period_metadata(
    *,
    reporting_period_type: ReportingPeriodType | str | None,
    fiscal_year: int | None,
    fiscal_period: str | None,
    period_start: date | None,
    period_end: date | None,
    is_ytd_flag: bool = False,
) -> tuple[str | None, int | None, str | None, bool, list[str]]:
    """Parse reporting period fields strictly without combining incompatible cadences.

    Returns (normalized_period_type, resolved_fiscal_year, resolved_fiscal_period, is_ytd, errors).
    """
    errors: list[str] = []
    fp_str = str(fiscal_period).strip().upper() if fiscal_period else None
    is_ytd = bool(is_ytd_flag or (fp_str and _YTD_RE.search(fp_str)))

    norm_type: str | None = None
    if isinstance(reporting_period_type, ReportingPeriodType):
        norm_type = reporting_period_type.value
    elif isinstance(reporting_period_type, str) and reporting_period_type.strip():
        lowered = reporting_period_type.strip().lower()
        mapping = {
            "q": ReportingPeriodType.QUARTERLY.value,
            "quarter": ReportingPeriodType.QUARTERLY.value,
            "quarterly": ReportingPeriodType.QUARTERLY.value,
            "h": ReportingPeriodType.HALF_YEARLY.value,
            "half_yearly": ReportingPeriodType.HALF_YEARLY.value,
            "semi_annual": ReportingPeriodType.HALF_YEARLY.value,
            "fy": ReportingPeriodType.ANNUAL.value,
            "a": ReportingPeriodType.ANNUAL.value,
            "annual": ReportingPeriodType.ANNUAL.value,
            "yearly": ReportingPeriodType.ANNUAL.value,
            "ttm": ReportingPeriodType.TTM.value,
        }
        norm_type = mapping.get(lowered, lowered)

    resolved_fy = fiscal_year
    if fp_str and not is_ytd:
        m = _QUARTER_RE.match(fp_str) or _QUARTER_ALT_RE.match(fp_str)
        if m:
            fp_year = int(m.group("year"))
            q_num = m.group("q")
            if resolved_fy is None:
                resolved_fy = fp_year
            elif resolved_fy != fp_year:
                errors.append(
                    f"Fiscal year ({resolved_fy}) conflicts with fiscal_period ({fp_str})"
                )
            fp_str = f"Q{q_num}"
            if norm_type is None:
                norm_type = ReportingPeriodType.QUARTERLY.value
        elif fp_str in {"Q1", "Q2", "Q3", "Q4"}:
            if norm_type is None:
                norm_type = ReportingPeriodType.QUARTERLY.value
        elif fp_str in {"FY", "ANNUAL", "YEAR"}:
            fp_str = "FY"
            if norm_type is None:
                norm_type = ReportingPeriodType.ANNUAL.value
        elif fp_str == "TTM":
            if norm_type is None:
                norm_type = ReportingPeriodType.TTM.value
        elif _ANNUAL_RE.match(fp_str):
            m_ann = _ANNUAL_RE.match(fp_str)
            if m_ann is None:
                raise ValueError(f"Invalid annual period format: {fp_str!r}")
            fp_year = int(m_ann.group("year"))
            if resolved_fy is None:
                resolved_fy = fp_year
            fp_str = "FY"
            if norm_type is None:
                norm_type = ReportingPeriodType.ANNUAL.value

    if is_ytd and norm_type == ReportingPeriodType.QUARTERLY.value:
        errors.append("YTD observations must not be classified as standalone quarterly values")

    if period_start is not None and period_end is not None and period_start > period_end:
        errors.append(f"period_start ({period_start}) must not follow period_end ({period_end})")

    # Never infer fiscal_year solely from date when missing: require explicit fiscal metadata.
    return norm_type, resolved_fy, fp_str, is_ytd, errors
