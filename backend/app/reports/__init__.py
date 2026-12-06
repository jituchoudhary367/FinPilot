"""Structured Research Report generation and export package."""

from app.reports.contracts import GeneratedReportDocument, KeyFindingItem
from app.reports.exporter import (
    SUPPORTED_CSV_DATASETS,
    compute_sha256,
    render_dataset_csv,
    render_report_markdown,
    render_report_pdf,
    sanitize_filename,
)
from app.reports.generator import build_report_from_research

__all__ = [
    "GeneratedReportDocument",
    "KeyFindingItem",
    "SUPPORTED_CSV_DATASETS",
    "build_report_from_research",
    "compute_sha256",
    "render_dataset_csv",
    "render_report_markdown",
    "render_report_pdf",
    "sanitize_filename",
]
