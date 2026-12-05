"""Sequential pipeline runner recording inspectable per-stage telemetry."""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.processing_types import ProcessingStageStatus, ProcessingStatus
from app.db.session import set_db_tenant_context
from app.models.data_processing_run import DataProcessingStage
from app.processing.pipeline.base import ProcessingStage
from app.processing.pipeline.context import PipelineContext


class ProcessingPipelineRunner:
    """Executes discrete processing stages with per-stage persistence and failure visibility."""

    def __init__(self, db: AsyncSession, stages: list[ProcessingStage]) -> None:
        self.db = db
        self.stages = sorted(stages, key=lambda s: s.stage_order)

    async def run(self, context: PipelineContext) -> list[DataProcessingStage]:
        completed_stages: list[DataProcessingStage] = []
        for stage in self.stages:
            stage_row = DataProcessingStage(
                workspace_id=context.workspace_id,
                run_id=context.run.id,
                stage_name=stage.stage_name,
                stage_order=stage.stage_order,
                status=ProcessingStageStatus.RUNNING.value,
                started_at=datetime.now(tz=UTC),
            )
            self.db.add(stage_row)
            await self.db.flush()

            try:
                counts = await stage.execute(context)
                stage_row.status = ProcessingStageStatus.COMPLETED.value
                stage_row.records_in = counts.get("records_in", 0)
                stage_row.records_out = counts.get("records_out", 0)
                stage_row.records_failed = counts.get("records_failed", 0)
                stage_row.stage_output = context.stage_outputs.get(stage.stage_name, {})
                stage_row.completed_at = datetime.now(tz=UTC)
                completed_stages.append(stage_row)
            except Exception as exc:
                if not self.db.in_transaction():
                    await set_db_tenant_context(
                        self.db, user_id=context.actor_user_id, workspace_id=context.workspace_id
                    )
                stage_row.status = ProcessingStageStatus.FAILED.value
                stage_row.records_failed = 1
                stage_row.error_details = {"error": str(exc)[:1000]}
                stage_row.stage_output = context.stage_outputs.get(stage.stage_name, {})
                stage_row.completed_at = datetime.now(tz=UTC)
                context.run.status = ProcessingStatus.FAILED.value
                context.run.error_message = str(exc)[:1000]
                context.run.completed_at = datetime.now(tz=UTC)
                context.run.updated_at = datetime.now(tz=UTC)
                raise

        if context.requires_review:
            context.run.status = ProcessingStatus.REQUIRES_REVIEW.value
        else:
            context.run.status = ProcessingStatus.VALIDATED.value
        context.run.completed_at = datetime.now(tz=UTC)
        context.run.updated_at = datetime.now(tz=UTC)
        context.run.summary = {
            "has_partial_failures": context.has_partial_failures,
            "requires_review": context.requires_review,
            "stages": context.stage_outputs,
        }
        return completed_stages
