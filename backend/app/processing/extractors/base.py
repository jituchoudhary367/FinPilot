"""Base interface for provider-aware financial data extractors."""

from abc import ABC, abstractmethod
from typing import Any

from app.core.processing_types import ProcessingDomain
from app.schemas.processing import ExtractionBatchResult


class BaseExtractor(ABC):
    """Contract implemented by each domain/provider financial extractor."""

    domain: ProcessingDomain

    @abstractmethod
    def extract(self, payload: dict[str, Any], *, provider_code: str) -> ExtractionBatchResult:
        """Transform raw preserved JSON payload into intermediate typed records."""
