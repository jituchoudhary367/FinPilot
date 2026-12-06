"""Centralized OutputCollector validating agent outputs, workspace ownership, and lineage."""

from dataclasses import dataclass, field
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.orchestration_types import OrchestrationFailureCategory
from app.guardrails.core.context import GuardrailContext
from app.guardrails.core.engine import GuardrailsEngine
from app.models.calculation_record import CalculationRecord
from app.models.evidence import EvidenceRecord
from app.models.orchestration import AgentOutputRecord
from app.schemas.orchestration import AgentOutput


@dataclass(slots=True)
class OutputValidationOutcome:
    """Validation result returned when storing an AgentOutput."""

    is_valid: bool
    validation_status: str
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    failure_category: OrchestrationFailureCategory | None = None
    validated_output: AgentOutput | None = None


class OutputCollector:
    """Validates schema, workspace provenance ownership, and duplicates before persistence."""

    async def validate_and_collect(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        agent_execution_id: UUID,
        raw_output: AgentOutput,
    ) -> OutputValidationOutcome:
        """Validate structured output and ensure referenced provenance stays inside tenant."""
        warnings: list[str] = list(raw_output.metadata.get("warnings") or [])
        errors: list[str] = []

        try:
            output = AgentOutput.model_validate(raw_output.model_dump())
        except ValidationError as exc:
            return OutputValidationOutcome(
                is_valid=False,
                validation_status="rejected",
                errors=[f"Schema validation failure: {exc}"],
                failure_category=OrchestrationFailureCategory.VALIDATION_ERROR,
            )

        existing = await db.scalar(
            select(AgentOutputRecord.id).where(
                AgentOutputRecord.workspace_id == workspace_id,
                AgentOutputRecord.agent_execution_id == agent_execution_id,
            )
        )
        if existing is not None:
            return OutputValidationOutcome(
                is_valid=False,
                validation_status="rejected",
                errors=[
                    f"Duplicate output already persisted for "
                    f"agent_execution_id={agent_execution_id}"
                ],
                failure_category=OrchestrationFailureCategory.VALIDATION_ERROR,
            )

        referenced_evidence_ids = {
            ref.evidence_id for ref in output.evidence_refs if ref.evidence_id is not None
        }
        for finding in output.findings:
            referenced_evidence_ids.update(finding.evidence_refs)

        if referenced_evidence_ids:
            owned_eids = set(
                (
                    await db.scalars(
                        select(EvidenceRecord.id).where(
                            EvidenceRecord.workspace_id == workspace_id,
                            EvidenceRecord.id.in_(referenced_evidence_ids),
                        )
                    )
                ).all()
            )
            foreign_eids = referenced_evidence_ids - owned_eids
            if foreign_eids:
                return OutputValidationOutcome(
                    is_valid=False,
                    validation_status="rejected",
                    errors=[
                        "Cross-workspace or non-existent evidence_id references: "
                        + ", ".join(str(x) for x in sorted(foreign_eids))
                    ],
                    failure_category=OrchestrationFailureCategory.AUTHORIZATION_ERROR,
                )

        referenced_calc_ids = set(output.calculation_refs)
        for ref in output.evidence_refs:
            if ref.calculation_id is not None:
                referenced_calc_ids.add(ref.calculation_id)
        for finding in output.findings:
            referenced_calc_ids.update(finding.calculation_refs)

        if referenced_calc_ids:
            owned_cids = set(
                (
                    await db.scalars(
                        select(CalculationRecord.id).where(
                            CalculationRecord.workspace_id == workspace_id,
                            CalculationRecord.id.in_(referenced_calc_ids),
                        )
                    )
                ).all()
            )
            foreign_cids = referenced_calc_ids - owned_cids
            if foreign_cids:
                return OutputValidationOutcome(
                    is_valid=False,
                    validation_status="rejected",
                    errors=[
                        "Cross-workspace or non-existent calculation_id references: "
                        + ", ".join(str(x) for x in sorted(foreign_cids))
                    ],
                    failure_category=OrchestrationFailureCategory.AUTHORIZATION_ERROR,
                )

        if not output.evidence_refs and not output.calculation_refs:
            warnings.append(
                "No direct evidence_refs or calculation_refs attached; "
                "downstream synthesis should mark unverified."
            )

        guard_res = GuardrailsEngine().check_output(
            output,
            GuardrailContext(
                workspace_id=workspace_id,
                agent_execution_id=agent_execution_id,
                agent_type=output.agent_type,
                workspace_owned_evidence_ids=referenced_evidence_ids,
                workspace_owned_calculation_ids=referenced_calc_ids,
            ),
        )
        for gw in guard_res.warnings:
            if gw.message not in warnings:
                warnings.append(gw.message)
        if not guard_res.allowed:
            return OutputValidationOutcome(
                is_valid=False,
                validation_status="rejected",
                warnings=warnings,
                errors=[v.message for v in guard_res.blocking_violations],
                failure_category=OrchestrationFailureCategory.VALIDATION_ERROR,
            )

        validation_status = "validated_with_warnings" if warnings else "validated"
        return OutputValidationOutcome(
            is_valid=True,
            validation_status=validation_status,
            warnings=warnings,
            errors=errors,
            validated_output=output,
        )
