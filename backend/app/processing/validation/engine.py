"""Orchestrates all 5 validation layers and emits explicit validation status reports."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.processing_types import ValidationOutcomeStatus
from app.models.raw_data_record import RawDataRecord
from app.processing.validation.consistency_validator import validate_cross_field_consistency
from app.processing.validation.financial_validator import validate_financial_values
from app.processing.validation.period_validator import validate_period_integrity
from app.processing.validation.provenance_validator import validate_provenance
from app.processing.validation.schema_validator import validate_schema
from app.schemas.processing import (
    NormalizedFinancialObservation,
    ValidationIssue,
    ValidationReport,
)

VALIDATOR_VERSION = "2026.12.v1"


async def validate_observation_batch(
    db: AsyncSession,
    *,
    workspace_id: UUID,
    raw_record: RawDataRecord,
    observations: list[NormalizedFinancialObservation],
) -> list[ValidationReport]:
    """Run schema, financial, period, cross-field consistency, and provenance validation."""
    prov_rules, prov_issues = await validate_provenance(
        db, workspace_id=workspace_id, raw_record=raw_record
    )

    seen_keys: set[tuple[str, str, str, str]] = set()
    reports: list[ValidationReport] = []
    now = datetime.now(tz=UTC)

    for obs in observations:
        rules_executed: list[str] = []
        all_issues: list[ValidationIssue] = []

        for layer_rules, layer_issues in (
            validate_schema(obs),
            validate_financial_values(obs),
            validate_period_integrity(obs, seen_keys=seen_keys),
            validate_cross_field_consistency(obs, observations),
            (prov_rules, prov_issues),
        ):
            rules_executed.extend(layer_rules)
            all_issues.extend(layer_issues)

        errors = [issue for issue in all_issues if issue.severity == "error"]
        warnings = [issue for issue in all_issues if issue.severity == "warning"]
        unresolved = [issue for issue in all_issues if issue.severity == "review"]

        if errors:
            outcome = ValidationOutcomeStatus.INVALID
        elif unresolved:
            outcome = ValidationOutcomeStatus.REQUIRES_REVIEW
        elif warnings:
            outcome = ValidationOutcomeStatus.VALID_WITH_WARNINGS
        else:
            outcome = ValidationOutcomeStatus.VALID

        reports.append(
            ValidationReport(
                validation_status=outcome,
                validator_version=VALIDATOR_VERSION,
                validated_at=now,
                rules_executed=rules_executed,
                errors=errors,
                warnings=warnings,
                unresolved_issues=unresolved,
            )
        )

    return reports
