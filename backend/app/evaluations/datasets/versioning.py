"""Deterministic checksum and version helpers for benchmark datasets."""

import hashlib
import json

from app.evaluations.core.contracts import BenchmarkCase


def compute_dataset_checksum(cases: list[BenchmarkCase]) -> str:
    """Compute canonical SHA-256 digest across sorted benchmark case definitions."""
    ordered = [c.model_dump(mode="json") for c in sorted(cases, key=lambda x: x.case_id)]
    serialized = json.dumps(ordered, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
