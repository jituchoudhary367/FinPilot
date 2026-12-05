"""Base abstractions for modular processing pipeline stages."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.processing.pipeline.context import PipelineContext


class ProcessingStage(ABC):
    """Interface implemented by every discrete financial processing pipeline stage."""

    stage_name: str
    stage_order: int

    @abstractmethod
    async def execute(self, context: "PipelineContext") -> dict[str, int]:
        """Execute this stage against mutable context and return record counters."""
