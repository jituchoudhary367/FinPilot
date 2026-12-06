"""Secure Markdown, PDF (fpdf2), and CSV export renderers for Research Reports."""

import csv
import hashlib
import io
import re
from pathlib import Path
from typing import Any

from fpdf import FPDF

from app.reports.contracts import GeneratedReportDocument

SUPPORTED_CSV_DATASETS: frozenset[str] = frozenset(
    {
        "financial_metrics",
        "historical_observations",
        "portfolio_holdings",
        "risk_register",
        "economic_indicators",
        "findings",
    }
)

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_filename(raw_title: str, *, suffix: str) -> str:
    """Create a filesystem-safe export filename bounded in length."""
    cleaned = _SAFE_NAME_RE.sub("_", raw_title.strip()).strip("._-") or "finpilot_report"
    cleaned = cleaned[:80]
    ext = suffix.lstrip(".")
    return f"{cleaned}.{ext}"


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hex digest of rendered export bytes."""
    return hashlib.sha256(data).hexdigest()


def _csv_safe_cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", " ").replace("\n", " ")
    if text.startswith(_CSV_FORMULA_PREFIXES):
        return "'" + text
    return text


def _pdf_safe_text(value: Any) -> str:
    if value is None:
        return ""
    text = (
        str(value)
        .replace("\u2014", "--")
        .replace("\u2013", "-")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2022", "*")
    )
    return text.encode("latin-1", "replace").decode("latin-1")


class _FinPilotPDF(FPDF):
    """Institutional PDF renderer with consistent headers and page numbering."""

    def __init__(self, doc_title: str, qa_status: str) -> None:
        super().__init__()
        self._doc_title = _pdf_safe_text(doc_title)[:70]
        self._qa_status = _pdf_safe_text(qa_status).upper()
        self._suppress_header = True
        self.set_auto_page_break(auto=True, margin=16)

    def header(self) -> None:
        if self._suppress_header:
            return
        self.set_font("Helvetica", "B", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 6, f"FinPilot Research Report | {self._doc_title}", align="L")
        self.set_x(self.l_margin)
        self.cell(0, 6, f"QA: {self._qa_status}", align="R")
        self.ln(8)
        self.set_draw_color(203, 213, 225)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self) -> None:
        self.set_y(-13)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, "Decision-Support Only - Not Personalized Investment Advice", align="L")
        self.set_x(self.l_margin)
        self.cell(0, 8, f"Page {self.page_no()}/{{nb}}", align="R")


def _pdf_section_heading(pdf: _FinPilotPDF, text: str) -> None:
    pdf.set_x(pdf.l_margin)
    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(15, 23, 42)
    pdf.multi_cell(pdf.epw, 7, _pdf_safe_text(text), new_x="LMARGIN", new_y="NEXT", wrapmode="CHAR")
    pdf.set_draw_color(37, 99, 235)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
    pdf.ln(3)


def _pdf_paragraph(pdf: _FinPilotPDF, text: str, *, bold: bool = False) -> None:
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B" if bold else "", 10)
    pdf.set_text_color(30, 41, 59)
    pdf.multi_cell(
        pdf.epw, 5.5, _pdf_safe_text(text), new_x="LMARGIN", new_y="NEXT", wrapmode="CHAR"
    )


def render_report_pdf(doc: GeneratedReportDocument, *, report_version: int) -> bytes:
    """Render an institutional PDF with Cover Page, TOC, Metrics, QA Status, & Appendix."""
    qa_status = doc.research_qa.qa_status or "pending"
    pdf = _FinPilotPDF(doc.cover.title, qa_status)
    pdf.alias_nb_pages()

    # Cover Page.
    pdf.add_page()
    pdf._suppress_header = True
    pdf.ln(18)
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(37, 99, 235)
    pdf.cell(0, 6, "FINPILOT INSTITUTIONAL RESEARCH REPORT", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(15, 23, 42)
    pdf.multi_cell(
        pdf.epw, 11, _pdf_safe_text(doc.cover.title), new_x="LMARGIN", new_y="NEXT", wrapmode="CHAR"
    )
    pdf.ln(6)

    if qa_status == "failed":
        pdf.set_x(pdf.l_margin)
        pdf.set_fill_color(254, 226, 226)
        pdf.set_text_color(185, 28, 28)
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(
            pdf.epw,
            7,
            "DIAGNOSTIC DRAFT - QA FAILED: Blocking quality or verification gates failed. "
            "Do not represent as quality-validated research.",
            fill=True,
            new_x="LMARGIN",
            new_y="NEXT",
            wrapmode="CHAR",
        )
        pdf.ln(4)

    meta_rows = [
        ("Entity", doc.cover.entity or "Multi-entity / Workspace"),
        ("Research Type", doc.cover.research_type),
        ("Research ID", str(doc.cover.research_id)),
        ("Report Version", f"v{report_version} ({doc.cover.generation_mode})"),
        ("Reporting Period", doc.cover.reporting_period or "Not specified"),
        ("QA Status", qa_status.upper()),
        ("Generated At", doc.cover.generated_at.isoformat()),
        (
            "Agent Versions",
            ", ".join(f"{k}={v}" for k, v in sorted(doc.cover.agent_versions.items())) or "none",
        ),
    ]
    for label, val in meta_rows:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_text_color(71, 85, 105)
        pdf.cell(48, 6, _pdf_safe_text(label + ":"), new_x="RIGHT", new_y="TOP")
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(15, 23, 42)
        pdf.multi_cell(
            pdf.epw - 48, 6, _pdf_safe_text(val), new_x="LMARGIN", new_y="NEXT", wrapmode="CHAR"
        )

    pdf.ln(8)
    _pdf_paragraph(pdf, doc.executive_summary.non_advisory_notice, bold=True)

    # Table of Contents.
    pdf._suppress_header = False
    pdf.add_page()
    _pdf_section_heading(pdf, "Table of Contents")
    toc_entries = [
        "1. Cover & Metadata",
        "2. Executive Summary",
        "3. Company Overview",
        "4. Industry & Market Analysis",
        "5. Financial Statement Analysis",
        "6. Risk Assessment",
        "7. Portfolio Analysis (when applicable)",
        "8. Economic Context",
        "9. Investment Committee Assessment",
        "10. Key Findings",
        "11. Assumptions & Limitations",
        "12. Research Quality Assurance (QA)",
        "13. Sources & Evidence Appendix",
    ]
    for item in toc_entries:
        _pdf_paragraph(pdf, item)

    # Analytical Content.
    pdf.add_page()
    _pdf_section_heading(pdf, "2. Executive Summary")
    _pdf_paragraph(pdf, doc.executive_summary.overall_assessment)
    if doc.executive_summary.classification:
        _pdf_paragraph(
            pdf,
            f"Committee Research Classification: {doc.executive_summary.classification}",
            bold=True,
        )
    if doc.executive_summary.major_findings:
        pdf.ln(2)
        _pdf_paragraph(pdf, "Major Findings:", bold=True)
        for mf in doc.executive_summary.major_findings:
            _pdf_paragraph(pdf, f"- {mf}")

    _pdf_section_heading(pdf, "3. Company Overview")
    if doc.company_overview.available:
        _pdf_paragraph(
            pdf,
            f"{doc.company_overview.company_name or ''} | "
            f"Sector: {doc.company_overview.sector or 'N/A'} | "
            f"Industry: {doc.company_overview.industry or 'N/A'} | "
            f"Country: {doc.company_overview.country or 'N/A'}",
        )
    else:
        _pdf_paragraph(pdf, doc.company_overview.omission_reason or "Not available.")

    _pdf_section_heading(pdf, "4. Industry & Market Analysis")
    if doc.industry_and_market.available:
        for drv in doc.industry_and_market.growth_drivers[:6]:
            _pdf_paragraph(pdf, f"- Driver: {drv}")
        if doc.industry_and_market.price_series:
            _pdf_paragraph(
                pdf,
                f"Persisted price series bars: {len(doc.industry_and_market.price_series)} "
                f"(Currency: {doc.industry_and_market.price_series_currency or 'USD'})",
            )
    else:
        _pdf_paragraph(pdf, doc.industry_and_market.omission_reason or "Not in run scope.")

    _pdf_section_heading(pdf, "5. Financial Statement Analysis")
    if doc.financial_statements.available and doc.financial_statements.financial_ratios:
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_fill_color(241, 245, 249)
        pdf.cell(48, 6, "Metric", border=1, fill=True)
        pdf.cell(28, 6, "Value", border=1, fill=True)
        pdf.cell(26, 6, "Unit/CCY", border=1, fill=True)
        pdf.cell(0, 6, "Formula & Source", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 8.5)
        for ratio in doc.financial_statements.financial_ratios[:20]:
            pdf.cell(48, 6, _pdf_safe_text(ratio.get("metric_name")), border=1)
            pdf.cell(28, 6, _pdf_safe_text(ratio.get("value") or "N/A"), border=1)
            unit_ccy = f"{ratio.get('unit') or ''} {ratio.get('currency') or ''}".strip()
            pdf.cell(26, 6, _pdf_safe_text(unit_ccy or "-"), border=1)
            pdf.cell(
                0,
                6,
                _pdf_safe_text(ratio.get("formula") or "")[:45],
                border=1,
                new_x="LMARGIN",
                new_y="NEXT",
            )
    else:
        _pdf_paragraph(pdf, doc.financial_statements.omission_reason or "Unavailable.")

    _pdf_section_heading(pdf, "6. Risk Assessment")
    if doc.risk_assessment.available:
        overall = doc.risk_assessment.overall_risk_assessment
        _pdf_paragraph(
            pdf,
            f"Overall Classification: {overall.get('classification', 'N/A')} | "
            f"Severities: {doc.risk_assessment.risk_severity}",
            bold=True,
        )
        for r in doc.risk_assessment.risk_register[:12]:
            _pdf_paragraph(
                pdf,
                f"- [{r.get('risk_category')}] ({r.get('severity')}): {r.get('description')}",
            )
    else:
        _pdf_paragraph(pdf, doc.risk_assessment.omission_reason or "Not in run scope.")

    _pdf_section_heading(pdf, "7. Portfolio Analysis")
    if doc.portfolio_analysis.applicable:
        _pdf_paragraph(
            pdf,
            doc.portfolio_analysis.diversification_assessment or "Portfolio profile generated.",
        )
    else:
        _pdf_paragraph(pdf, doc.portfolio_analysis.omission_reason or "Not applicable.")

    _pdf_section_heading(pdf, "8. Economic Context")
    if doc.economic_context.available:
        for ind in doc.economic_context.economic_indicators[:10]:
            period = ind.get("observation_period") or ind.get("observation_date")
            _pdf_paragraph(
                pdf,
                f"- {ind.get('indicator_code')} ({period}): "
                f"{ind.get('value')} {ind.get('unit') or ''}",
            )
    else:
        _pdf_paragraph(pdf, doc.economic_context.omission_reason or "Not in run scope.")

    _pdf_section_heading(pdf, "9. Investment Committee Assessment")
    if doc.investment_committee.available:
        _pdf_paragraph(pdf, doc.investment_committee.executive_assessment or "")
        for c in doc.investment_committee.cross_agent_conflicts:
            _pdf_paragraph(pdf, f"- Conflict: {c}")
    else:
        _pdf_paragraph(pdf, doc.investment_committee.omission_reason or "Not in run scope.")

    _pdf_section_heading(pdf, "10. Key Findings")
    for kf in doc.key_findings[:25]:
        _pdf_paragraph(
            pdf,
            f"* {kf.title} [{kf.agent_type}, {kf.claim_type}, "
            f"QA={kf.verification_status or 'unreviewed'}]: {kf.statement}",
        )

    _pdf_section_heading(pdf, "11. Assumptions & Limitations")
    for lim in doc.assumptions_and_limitations.limitations:
        _pdf_paragraph(pdf, f"- Limitation: {lim}")
    for q in doc.assumptions_and_limitations.unresolved_questions:
        _pdf_paragraph(pdf, f"- Unresolved: {q}")

    _pdf_section_heading(pdf, "12. Research Quality Assurance (QA)")
    _pdf_paragraph(
        pdf,
        f"QA Status: {doc.research_qa.qa_status.upper()} | "
        f"Verified={doc.research_qa.verified_claims}, "
        f"Unsupported={doc.research_qa.unsupported_claims}, "
        f"Contradicted={doc.research_qa.contradicted_claims}, "
        f"Unverifiable={doc.research_qa.unverifiable_claims}",
        bold=True,
    )
    if doc.research_qa.diagnostic_notice:
        _pdf_paragraph(pdf, doc.research_qa.diagnostic_notice)
    for gate in doc.research_qa.quality_gate_results:
        _pdf_paragraph(
            pdf,
            f"- Gate {gate.get('gate_name')}: {'PASS' if gate.get('passed') else 'FAIL'} "
            f"({gate.get('reason')})",
        )

    _pdf_section_heading(pdf, "13. Sources & Evidence Appendix")
    if doc.sources_and_evidence:
        for ev in doc.sources_and_evidence:
            _pdf_paragraph(
                pdf,
                f"- {ev.evidence_id} | {ev.source_name or ev.provider_code or 'Source'} "
                f"[{ev.trust_tier or '-'}] ({ev.evidence_type}, {ev.validation_status}) "
                f"pub={ev.publication_date or 'N/A'}",
            )
    else:
        _pdf_paragraph(pdf, "No evidence records linked to this research run.")

    out = pdf.output()
    return bytes(out)


def render_report_markdown(doc: GeneratedReportDocument, *, report_version: int) -> bytes:
    """Render structured 13-section Markdown report preserving citations and QA notices."""
    lines: list[str] = [
        f"# {doc.cover.title}",
        "",
        f"- **Report Version**: `v{report_version}` ({doc.cover.generation_mode})",
        f"- **Research ID**: `{doc.cover.research_id}`",
        f"- **Workspace ID**: `{doc.cover.workspace_id}`",
        f"- **Research Type**: `{doc.cover.research_type}`",
        f"- **Entity**: {doc.cover.entity or 'Unspecified'}",
        f"- **Reporting Period**: {doc.cover.reporting_period or 'Unspecified'}",
        f"- **QA Status**: `{doc.research_qa.qa_status.upper()}`",
        f"- **Generated At**: `{doc.cover.generated_at.isoformat()}`",
        "",
    ]
    if doc.research_qa.qa_status == "failed":
        lines.extend(
            [
                "> **WARNING — DIAGNOSTIC DRAFT ONLY (FAILED QA)**: "
                "Blocking quality or verification gates failed. This report is NOT validated.",
                "",
            ]
        )

    lines.extend(
        [
            "## 2. Executive Summary",
            "",
            doc.executive_summary.overall_assessment,
            "",
            f"> {doc.executive_summary.non_advisory_notice}",
            "",
            "## 3. Company Overview",
            "",
            (
                f"**{doc.company_overview.company_name}** "
                f"({doc.company_overview.sector or 'N/A'} / "
                f"{doc.company_overview.industry or 'N/A'}, "
                f"{doc.company_overview.country or 'N/A'})"
                if doc.company_overview.available
                else (doc.company_overview.omission_reason or "Not available.")
            ),
            "",
            "## 4. Industry & Market Analysis",
            "",
        ]
    )
    if doc.industry_and_market.available:
        for d in doc.industry_and_market.growth_drivers:
            lines.append(f"- **Driver**: {d}")
        lines.append(
            f"- **Price observations persisted**: {len(doc.industry_and_market.price_series)}"
        )
    else:
        lines.append(doc.industry_and_market.omission_reason or "Not available.")

    lines.extend(["", "## 5. Financial Statement Analysis", ""])
    if doc.financial_statements.available and doc.financial_statements.financial_ratios:
        lines.extend(
            [
                "| Metric | Value | Unit | Currency | Status | Formula |",
                "|---|---:|---|---|---|---|",
            ]
        )
        for r in doc.financial_statements.financial_ratios:
            lines.append(
                f"| {r.get('metric_name')} | {r.get('value') or 'N/A'} | "
                f"{r.get('unit') or '-'} | {r.get('currency') or '-'} | "
                f"{r.get('status')} | `{r.get('formula') or ''}` |"
            )
    else:
        lines.append(doc.financial_statements.omission_reason or "Unavailable.")

    lines.extend(["", "## 6. Risk Assessment", ""])
    if doc.risk_assessment.available:
        lines.append(
            f"- **Overall Classification**: "
            f"`{doc.risk_assessment.overall_risk_assessment.get('classification', 'N/A')}`"
        )
        for rk in doc.risk_assessment.risk_register:
            lines.append(
                f"- **[{rk.get('risk_category')}] ({rk.get('severity')})**: {rk.get('description')}"
            )
    else:
        lines.append(doc.risk_assessment.omission_reason or "Not available.")

    lines.extend(["", "## 7. Portfolio Analysis", ""])
    lines.append(
        doc.portfolio_analysis.diversification_assessment
        if doc.portfolio_analysis.applicable and doc.portfolio_analysis.diversification_assessment
        else (doc.portfolio_analysis.omission_reason or "Not applicable.")
    )

    lines.extend(["", "## 8. Economic Context", ""])
    if doc.economic_context.available:
        for ind in doc.economic_context.economic_indicators:
            lines.append(
                f"- `{ind.get('indicator_code')}` "
                f"({ind.get('observation_period') or ind.get('observation_date')}): "
                f"**{ind.get('value')}** {ind.get('unit') or ''}"
            )
    else:
        lines.append(doc.economic_context.omission_reason or "Not available.")

    lines.extend(["", "## 9. Investment Committee Assessment", ""])
    if doc.investment_committee.available:
        lines.append(doc.investment_committee.executive_assessment or "")
        for cf in doc.investment_committee.cross_agent_conflicts:
            lines.append(f"- **Cross-Agent Conflict**: {cf}")
    else:
        lines.append(doc.investment_committee.omission_reason or "Not available.")

    lines.extend(["", "## 10. Key Findings", ""])
    for kf in doc.key_findings:
        lines.append(
            f"- **{kf.title}** (`{kf.agent_type}`, `{kf.claim_type}`, "
            f"QA=`{kf.verification_status or 'unreviewed'}`): {kf.statement} "
            f"(evidence={len(kf.evidence_refs)}, calcs={len(kf.calculation_refs)})"
        )

    lines.extend(["", "## 11. Assumptions & Limitations", ""])
    for a in doc.assumptions_and_limitations.assumptions:
        lines.append(f"- **Assumption**: {a}")
    for lim in doc.assumptions_and_limitations.limitations:
        lines.append(f"- **Limitation**: {lim}")
    for q in doc.assumptions_and_limitations.unresolved_questions:
        lines.append(f"- **Unresolved Question**: {q}")

    lines.extend(
        [
            "",
            "## 12. Research Quality Assurance (QA)",
            "",
            f"- **QA Status**: `{doc.research_qa.qa_status}`",
            f"- **Claims Summary**: verified={doc.research_qa.verified_claims}, "
            f"unsupported={doc.research_qa.unsupported_claims}, "
            f"contradicted={doc.research_qa.contradicted_claims}, "
            f"unverifiable={doc.research_qa.unverifiable_claims}",
        ]
    )
    for g in doc.research_qa.quality_gate_results:
        lines.append(
            f"- Gate `{g.get('gate_name')}`: **{'PASS' if g.get('passed') else 'FAIL'}** — "
            f"{g.get('reason')}"
        )

    lines.extend(["", "## 13. Sources & Evidence Appendix", ""])
    if doc.sources_and_evidence:
        lines.extend(
            [
                "| Evidence ID | Source | Trust Tier | Type | Validation | Pub Date |",
                "|---|---|---|---|---|---|",
            ]
        )
        for ev in doc.sources_and_evidence:
            lines.append(
                f"| `{ev.evidence_id}` | {ev.source_name or ev.provider_code or '-'} | "
                f"{ev.trust_tier or '-'} | {ev.evidence_type} | {ev.validation_status} | "
                f"{ev.publication_date or 'N/A'} |"
            )
    else:
        lines.append("No evidence records attached.")

    return "\n".join(lines).encode("utf-8")


def render_dataset_csv(doc: GeneratedReportDocument, *, dataset_key: str) -> bytes:
    """Export one structured tabular dataset cleanly as formula-safe CSV."""
    if dataset_key not in SUPPORTED_CSV_DATASETS:
        raise ValueError(f"Unsupported CSV dataset_key: {dataset_key!r}")

    buf = io.StringIO()
    writer = csv.writer(buf)

    if dataset_key == "financial_metrics":
        writer.writerow(
            [
                "metric_name",
                "value",
                "unit",
                "currency",
                "status",
                "source_kind",
                "formula",
                "formula_version",
                "calculation_id",
            ]
        )
        for r in doc.financial_statements.financial_ratios:
            writer.writerow(
                [
                    _csv_safe_cell(r.get("metric_name")),
                    _csv_safe_cell(r.get("value")),
                    _csv_safe_cell(r.get("unit")),
                    _csv_safe_cell(r.get("currency")),
                    _csv_safe_cell(r.get("status")),
                    _csv_safe_cell(r.get("source_kind")),
                    _csv_safe_cell(r.get("formula")),
                    _csv_safe_cell(r.get("formula_version")),
                    _csv_safe_cell(r.get("calculation_id")),
                ]
            )
    elif dataset_key == "historical_observations":
        writer.writerow(
            [
                "metric_code",
                "metric_name",
                "value",
                "unit",
                "currency",
                "reporting_period_type",
                "period_start",
                "period_end",
                "evidence_id",
            ]
        )
        for m in doc.financial_statements.historical_metrics_rows:
            writer.writerow(
                [
                    _csv_safe_cell(m.get("metric_code")),
                    _csv_safe_cell(m.get("metric_name")),
                    _csv_safe_cell(m.get("value")),
                    _csv_safe_cell(m.get("unit")),
                    _csv_safe_cell(m.get("currency")),
                    _csv_safe_cell(m.get("reporting_period_type")),
                    _csv_safe_cell(m.get("period_start")),
                    _csv_safe_cell(m.get("period_end")),
                    _csv_safe_cell(m.get("evidence_id")),
                ]
            )
    elif dataset_key == "portfolio_holdings":
        writer.writerow(
            [
                "ticker",
                "asset_class",
                "sector",
                "country",
                "currency",
                "quantity",
                "unit_price",
                "market_value",
                "weight_pct",
            ]
        )
        for h in doc.portfolio_analysis.holdings_analysis:
            writer.writerow(
                [
                    _csv_safe_cell(h.get("ticker")),
                    _csv_safe_cell(h.get("asset_class")),
                    _csv_safe_cell(h.get("sector")),
                    _csv_safe_cell(h.get("country")),
                    _csv_safe_cell(h.get("currency")),
                    _csv_safe_cell(h.get("quantity")),
                    _csv_safe_cell(h.get("unit_price")),
                    _csv_safe_cell(h.get("market_value")),
                    _csv_safe_cell(h.get("weight_pct")),
                ]
            )
    elif dataset_key == "risk_register":
        writer.writerow(
            [
                "risk_id",
                "risk_category",
                "severity",
                "likelihood",
                "potential_impact",
                "time_horizon",
                "description",
            ]
        )
        for r in doc.risk_assessment.risk_register:
            writer.writerow(
                [
                    _csv_safe_cell(r.get("risk_id")),
                    _csv_safe_cell(r.get("risk_category")),
                    _csv_safe_cell(r.get("severity")),
                    _csv_safe_cell(r.get("likelihood")),
                    _csv_safe_cell(r.get("potential_impact")),
                    _csv_safe_cell(r.get("time_horizon")),
                    _csv_safe_cell(r.get("description")),
                ]
            )
    elif dataset_key == "economic_indicators":
        writer.writerow(
            [
                "indicator_code",
                "indicator_name",
                "observation_period",
                "value",
                "unit",
                "measure_basis",
                "revision_number",
                "evidence_id",
            ]
        )
        for e in doc.economic_context.economic_indicators:
            writer.writerow(
                [
                    _csv_safe_cell(e.get("indicator_code")),
                    _csv_safe_cell(e.get("indicator_name")),
                    _csv_safe_cell(e.get("observation_period") or e.get("observation_date")),
                    _csv_safe_cell(e.get("value")),
                    _csv_safe_cell(e.get("unit")),
                    _csv_safe_cell(e.get("measure_basis")),
                    _csv_safe_cell(e.get("revision_number")),
                    _csv_safe_cell(e.get("evidence_id")),
                ]
            )
    elif dataset_key == "findings":
        writer.writerow(
            [
                "finding_id",
                "agent_type",
                "claim_type",
                "verification_status",
                "reporting_period",
                "title",
                "statement",
                "evidence_count",
                "calculation_count",
            ]
        )
        for kf in doc.key_findings:
            writer.writerow(
                [
                    _csv_safe_cell(kf.finding_id),
                    _csv_safe_cell(kf.agent_type),
                    _csv_safe_cell(kf.claim_type),
                    _csv_safe_cell(kf.verification_status or "unreviewed"),
                    _csv_safe_cell(kf.reporting_period),
                    _csv_safe_cell(kf.title),
                    _csv_safe_cell(kf.statement),
                    len(kf.evidence_refs),
                    len(kf.calculation_refs),
                ]
            )

    return buf.getvalue().encode("utf-8")


__all__ = [
    "SUPPORTED_CSV_DATASETS",
    "Path",
    "compute_sha256",
    "render_dataset_csv",
    "render_report_markdown",
    "render_report_pdf",
    "sanitize_filename",
]
