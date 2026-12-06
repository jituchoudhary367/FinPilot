"""Dataset loader helper supporting filtering by dataset, agent_type, or tags."""

from app.evaluations.core.contracts import BenchmarkCase
from app.evaluations.datasets.dataset_registry import (
    DatasetCatalogEntry,
    EvaluationDatasetRegistry,
)


def load_benchmark_cases(
    *,
    dataset_key: str | None = None,
    agent_type: str | None = None,
    tags: list[str] | None = None,
    registry: EvaluationDatasetRegistry | None = None,
) -> tuple[DatasetCatalogEntry | None, list[BenchmarkCase]]:
    """Load curated benchmark cases filtered by dataset_key, agent_type, and optional tags."""
    reg = registry or EvaluationDatasetRegistry()
    entry: DatasetCatalogEntry | None = None
    cases: list[BenchmarkCase] = []

    if dataset_key:
        entry = reg.get(dataset_key)
        if entry is None:
            return None, []
        cases = list(entry.cases)
    else:
        for ds in reg.list_datasets():
            cases.extend(ds.cases)

    if agent_type:
        cases = [c for c in cases if c.agent_id == agent_type]
    if tags:
        req_tags = set(tags)
        cases = [c for c in cases if req_tags.intersection(c.tags)]

    return entry, cases
