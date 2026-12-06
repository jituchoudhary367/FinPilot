"""ClaimVerificationEngine orchestrating extraction and Stages 1-4 verification."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.quality_types import VERIFIER_VERSION, VerificationStatus
from app.models.calculation_record import CalculationRecord
from app.models.evidence import EvidenceRecord
from app.models.financial_metric import FinancialMetric
from app.models.reconciliation_record import ReconciliationRecord
from app.models.source import Source
from app.schemas.orchestration import AgentOutput
from app.verification.claim_extractor import extract_claims_from_output
from app.verification.contracts import ClaimVerificationResult, VerificationReport
from app.verification.evidence_verifier import verify_claim_against_evidence
from app.verification.numerical_verifier import verify_claim_numerically


class ClaimVerificationEngine:
    """Workspace-scoped engine verifying agent claims against Phase 3/5 data & evidence."""

    async def verify_outputs(
        self,
        db: AsyncSession,
        *,
        workspace_id: UUID,
        research_id: UUID,
        outputs: list[AgentOutput],
        entity_reference: str | None = None,
        company_id: UUID | None = None,
        portfolio_holdings: list[dict[str, Any]] | None = None,
    ) -> VerificationReport:
        """Extract claims across all agent outputs and run Stages 1-4 verification."""
        extracted = []
        for out in outputs:
            extracted.extend(
                extract_claims_from_output(
                    out,
                    research_id=research_id,
                    entity_reference=entity_reference,
                )
            )

        ev_ids: set[UUID] = set()
        calc_ids: set[UUID] = set()
        for claim in extracted:
            ev_ids.update(claim.evidence_references)
            calc_ids.update(claim.calculation_references)

        evidence_by_id: dict[UUID, EvidenceRecord] = {}
        sources_by_id: dict[UUID, Source] = {}
        if ev_ids:
            ev_rows = list(
                (
                    await db.scalars(
                        select(EvidenceRecord).where(
                            EvidenceRecord.workspace_id == workspace_id,
                            EvidenceRecord.id.in_(ev_ids),
                        )
                    )
                ).all()
            )
            evidence_by_id = {r.id: r for r in ev_rows}
            src_ids = {r.source_id for r in ev_rows}
            if src_ids:
                src_rows = list(
                    (await db.scalars(select(Source).where(Source.id.in_(src_ids)))).all()
                )
                sources_by_id = {s.id: s for s in src_rows}

        calculations_by_id: dict[UUID, CalculationRecord] = {}
        if calc_ids:
            calc_rows = list(
                (
                    await db.scalars(
                        select(CalculationRecord).where(
                            CalculationRecord.workspace_id == workspace_id,
                            CalculationRecord.id.in_(calc_ids),
                        )
                    )
                ).all()
            )
            calculations_by_id = {c.id: c for c in calc_rows}

        metrics: list[FinancialMetric] = []
        if company_id is not None:
            metrics = list(
                (
                    await db.scalars(
                        select(FinancialMetric).where(
                            FinancialMetric.workspace_id == workspace_id,
                            FinancialMetric.company_id == company_id,
                        )
                    )
                ).all()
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

        results: list[ClaimVerificationResult] = []
        numerical_discrepancies: list[dict[str, Any]] = []
        missing_evidence: list[dict[str, Any]] = []
        stale_evidence: list[dict[str, Any]] = []

        for claim in extracted:
            num_cmp = verify_claim_numerically(
                claim,
                calculations_by_id=calculations_by_id,
                metrics=metrics,
                portfolio_holdings=portfolio_holdings,
            )
            res, stale_hit = verify_claim_against_evidence(
                claim,
                evidence_by_id=evidence_by_id,
                sources_by_id=sources_by_id,
                reconciliations=reconciliations,
                numerical_comparison=num_cmp,
            )
            results.append(res)
            if num_cmp is not None and not num_cmp.within_tolerance:
                numerical_discrepancies.append(num_cmp.model_dump(mode="json"))
            if res.verification_status == VerificationStatus.UNSUPPORTED:
                missing_evidence.append(
                    {
                        "claim_id": res.claim_id,
                        "agent_type": res.agent_type,
                        "reason": res.discrepancy_details or "Missing or invalid evidence",
                    }
                )
            if stale_hit is not None:
                stale_evidence.append(stale_hit)

        conflicting_obs = [
            {
                "metric_code": r.metric_code,
                "period_key": r.period_key,
                "conflict_status": r.conflict_status,
                "rationale": r.rationale,
            }
            for r in reconciliations
            if r.conflict_status in ("unresolved_conflict", "restated")
        ]

        return VerificationReport(
            research_id=research_id,
            verifier_version=VERIFIER_VERSION,
            total_claims=len(results),
            verified_count=sum(
                1 for r in results if r.verification_status == VerificationStatus.VERIFIED
            ),
            partially_verified_count=sum(
                1 for r in results if r.verification_status == VerificationStatus.PARTIALLY_VERIFIED
            ),
            unsupported_count=sum(
                1 for r in results if r.verification_status == VerificationStatus.UNSUPPORTED
            ),
            contradicted_count=sum(
                1 for r in results if r.verification_status == VerificationStatus.CONTRADICTED
            ),
            unverifiable_count=sum(
                1 for r in results if r.verification_status == VerificationStatus.UNVERIFIABLE
            ),
            not_applicable_count=sum(
                1 for r in results if r.verification_status == VerificationStatus.NOT_APPLICABLE
            ),
            results=results,
            numerical_discrepancies=numerical_discrepancies,
            missing_evidence=missing_evidence,
            stale_evidence=stale_evidence,
            conflicting_observations=conflicting_obs,
        )
