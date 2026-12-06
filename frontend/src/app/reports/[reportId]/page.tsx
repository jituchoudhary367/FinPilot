"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  Download,
  ExternalLink,
  RefreshCw,
  Share2,
  ShieldAlert,
  Trash2,
} from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { HorizontalBarBreakdown, SparklineChartCard } from "@/components/charts/financial-charts";
import { FeedbackFormCard } from "@/components/common/feedback-modal";
import {
  formatCategoryLabel,
  formatDateTime,
  QAStatusBadge,
} from "@/components/common/status-badges";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  exportReportArtifact,
  generateReport,
  getFindingEvidence,
  getReportDetail,
  listReportExports,
  listReportShares,
  listReportVersions,
  revokeReportShare,
  shareReport,
} from "@/services/reports";
import { rerunResearchRun } from "@/services/research";
import { listWorkspaceMembers } from "@/services/workspaces";
import type {
  FindingEvidenceDetail,
  ReportDetail,
  ReportExportRecord,
  ReportShareRecord,
  ReportVersionSummary,
} from "@/types/reports";
import type { WorkspaceMember } from "@/types/workspace";

const CSV_DATASETS = [
  { key: "financial_metrics", label: "Financial Ratios" },
  { key: "historical_observations", label: "Historical Financial Metrics" },
  { key: "portfolio_holdings", label: "Portfolio Holdings" },
  { key: "risk_register", label: "Risk Register" },
  { key: "economic_indicators", label: "Economic Indicators" },
  { key: "findings", label: "Key Findings" },
];

const SECTIONS = [
  { id: "sec-cover", label: "1. Cover & Metadata" },
  { id: "sec-exec", label: "2. Executive Summary" },
  { id: "sec-company", label: "3. Company Overview" },
  { id: "sec-industry", label: "4. Industry & Market" },
  { id: "sec-financials", label: "5. Financial Statements" },
  { id: "sec-risk", label: "6. Risk Assessment" },
  { id: "sec-portfolio", label: "7. Portfolio Analysis" },
  { id: "sec-economic", label: "8. Economic Context" },
  { id: "sec-ic", label: "9. Investment Committee" },
  { id: "sec-findings", label: "10. Key Findings" },
  { id: "sec-assumptions", label: "11. Assumptions & Gaps" },
  { id: "sec-qa", label: "12. Research QA" },
  { id: "sec-appendix", label: "13. Sources & Appendix" },
];

function triggerBrowserDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function ReportViewerContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const params = useParams<{ reportId: string }>();
  const router = useRouter();
  const reportId = params?.reportId ?? "";

  const [report, setReport] = useState<ReportDetail | null>(null);
  const [versions, setVersions] = useState<ReportVersionSummary[]>([]);
  const [exportsList, setExportsList] = useState<ReportExportRecord[]>([]);
  const [shares, setShares] = useState<ReportShareRecord[]>([]);
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [selectedVersion, setSelectedVersion] = useState<number | undefined>(undefined);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [selectedFinding, setSelectedFinding] = useState<FindingEvidenceDetail | null>(null);
  const [findingLoading, setFindingLoading] = useState(false);

  const [csvDataset, setCsvDataset] = useState("financial_metrics");
  const [allowDiagnosticExport, setAllowDiagnosticExport] = useState(false);
  const [exportBusy, setExportBusy] = useState(false);

  const [shareUserId, setShareUserId] = useState("");
  const [shareAccess, setShareAccess] = useState<"view" | "comment">("view");
  const [shareNote, setShareNote] = useState("");
  const [shareBusy, setShareBusy] = useState(false);

  const loadAll = useCallback(
    async (versionOverride?: number) => {
      if (!activeWorkspace || !reportId) return;
      setLoading(true);
      setError(null);
      try {
        const [detail, vers, exps, shs, mems] = await Promise.all([
          getReportDetail(activeWorkspace.id, reportId, versionOverride),
          listReportVersions(activeWorkspace.id, reportId).catch(() => ({ items: [] })),
          listReportExports(activeWorkspace.id, reportId).catch(() => ({ items: [] })),
          listReportShares(activeWorkspace.id, reportId).catch(() => ({ items: [] })),
          listWorkspaceMembers(activeWorkspace.id).catch(() => []),
        ]);
        setReport(detail);
        setVersions(vers.items);
        setExportsList(exps.items);
        setShares(shs.items);
        setMembers(mems);
        if (!shareUserId && mems.length > 0) {
          setShareUserId(mems[0]!.user_id);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load report");
      } finally {
        setLoading(false);
      }
    },
    [activeWorkspace, reportId, shareUserId]
  );

  useEffect(() => {
    void loadAll(selectedVersion);
  }, [loadAll, selectedVersion]);

  async function handleInspectFinding(findingId: string): Promise<void> {
    if (!activeWorkspace) return;
    setFindingLoading(true);
    try {
      const res = await getFindingEvidence(activeWorkspace.id, findingId);
      setSelectedFinding(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to inspect finding evidence");
    } finally {
      setFindingLoading(false);
    }
  }

  async function handleExport(format: "pdf" | "markdown" | "csv"): Promise<void> {
    if (!activeWorkspace || !report || exportBusy) return;
    setExportBusy(true);
    setError(null);
    setActionMsg(null);
    try {
      const artifact = await exportReportArtifact(activeWorkspace.id, report.id, {
        export_format: format,
        version_number: report.active_version.version_number,
        dataset_key: format === "csv" ? csvDataset : undefined,
        allow_failed_diagnostic: allowDiagnosticExport,
      });
      triggerBrowserDownload(
        artifact.blob,
        artifact.filename ?? `finpilot-report-v${report.active_version.version_number}.${format}`
      );
      setActionMsg(
        `Exported ${format.toUpperCase()} artifact${
          artifact.checksumSha256 ? ` (SHA-256: ${artifact.checksumSha256.slice(0, 12)}...)` : ""
        }`
      );
      const updatedExports = await listReportExports(activeWorkspace.id, report.id);
      setExportsList(updatedExports.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    } finally {
      setExportBusy(false);
    }
  }

  async function handleShare(): Promise<void> {
    if (!activeWorkspace || !report || !shareUserId || shareBusy) return;
    setShareBusy(true);
    setError(null);
    try {
      await shareReport(activeWorkspace.id, report.id, {
        shared_with_user_id: shareUserId,
        access_level: shareAccess,
        note: shareNote.trim() || undefined,
      });
      setShareNote("");
      setActionMsg("Workspace report share granted.");
      const updated = await listReportShares(activeWorkspace.id, report.id);
      setShares(updated.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to share report");
    } finally {
      setShareBusy(false);
    }
  }

  async function handleRevokeShare(shareId: string): Promise<void> {
    if (!activeWorkspace || !report) return;
    try {
      await revokeReportShare(activeWorkspace.id, report.id, shareId);
      const updated = await listReportShares(activeWorkspace.id, report.id);
      setShares(updated.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to revoke share");
    }
  }

  async function handleRegenerateVersion(): Promise<void> {
    if (!activeWorkspace || !report) return;
    setError(null);
    try {
      const updated = await generateReport(activeWorkspace.id, {
        research_id: report.research_id,
        force_new_version: true,
      });
      setSelectedVersion(updated.active_version.version_number);
      await loadAll(updated.active_version.version_number);
      setActionMsg(`Generated immutable report v${updated.active_version.version_number}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to regenerate report version");
    }
  }

  async function handleRerunResearch(): Promise<void> {
    if (!activeWorkspace || !report) return;
    try {
      const res = await rerunResearchRun(activeWorkspace.id, report.research_id, {
        reason: "Analyst launched updated iteration from Report Viewer",
      });
      router.push(`/research/${res.run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to trigger research iteration");
    }
  }

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
          <CardDescription>Select a workspace to inspect reports.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  if (loading && !report) {
    return <p className="text-sm text-muted-foreground">Loading research report...</p>;
  }

  if (!report) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Report Not Found</CardTitle>
          <CardDescription>{error ?? "Unable to locate this workspace report."}</CardDescription>
        </CardHeader>
        <CardContent>
          <Link href="/reports">
            <Button variant="outline">Back to Reports</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const doc = report.document;
  const qaFailed =
    doc.research_qa.qa_status.toLowerCase() === "failed" || !report.is_approved_for_export;
  const canModify = activeWorkspace.current_user_role !== "viewer";

  const priceChartPoints = doc.industry_and_market.price_series.map((bar) => ({
    label: bar.timestamp.slice(0, 10),
    value: Number(bar.close_price),
    currency: bar.currency,
  }));

  const histMetricPoints = doc.financial_statements.historical_metrics_rows.map((m) => ({
    label: `${m.metric_code} (${m.period_end})`,
    value: Number(m.value),
    unit: m.currency ? `${m.unit} ${m.currency}` : m.unit,
  }));

  const exposureBars = Object.entries(doc.portfolio_analysis.sector_exposure).map(([k, v]) => {
    const pct = Number.parseFloat(String(v).replace("%", "")) || 0;
    return { label: k, valueText: String(v), numericPercent: pct };
  });

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link
            href="/reports"
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            All Reports
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">{doc.cover.title}</h1>
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <span>{formatCategoryLabel(doc.cover.research_type)}</span>
            {doc.cover.entity ? <span>· {doc.cover.entity}</span> : null}
            <span>· Version v{report.active_version.version_number}</span>
            <QAStatusBadge status={doc.research_qa.qa_status} />
            <Badge variant="outline">{doc.cover.generation_mode}</Badge>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {versions.length > 0 ? (
            <select
              aria-label="Select report version"
              className="h-9 rounded-md border border-input bg-background px-2.5 text-xs"
              value={report.active_version.version_number}
              onChange={(e) => setSelectedVersion(Number(e.target.value))}
            >
              {versions.map((v) => (
                <option key={v.id} value={v.version_number}>
                  v{v.version_number} ({v.generation_mode})
                </option>
              ))}
            </select>
          ) : null}

          {canModify ? (
            <>
              <Button variant="outline" size="sm" onClick={() => void handleRegenerateVersion()}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Snapshot New Version
              </Button>
              <Button variant="outline" size="sm" onClick={() => void handleRerunResearch()}>
                Run Iteration
              </Button>
            </>
          ) : null}
          <Link href={`/research/${report.research_id}`}>
            <Button variant="ghost" size="sm">
              Workflow Trace
            </Button>
          </Link>
        </div>
      </div>

      {/* Prominent Non-Advisory Notice & Failed QA Warning */}
      <Card className="border-amber-200 bg-amber-50/70">
        <CardContent className="flex items-start gap-2.5 p-3.5 text-xs text-amber-950">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
          <p>{doc.executive_summary.non_advisory_notice}</p>
        </CardContent>
      </Card>

      {qaFailed ? (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-lg border-2 border-rose-400 bg-rose-50 p-4 text-sm text-rose-950"
        >
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-rose-700" aria-hidden="true" />
          <div>
            <p className="font-bold">DIAGNOSTIC DRAFT ONLY — QA QUALITY GATES FAILED</p>
            <p className="mt-1 text-xs">
              {doc.research_qa.diagnostic_notice ??
                "Blocking verification or guardrail gates failed. Standard institutional exports are blocked unless explicitly overridden for internal diagnostics."}
            </p>
          </div>
        </div>
      ) : null}

      {error ? (
        <div
          className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900"
          role="alert"
        >
          {error}
        </div>
      ) : null}

      {actionMsg ? (
        <div
          className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900"
          role="status"
        >
          {actionMsg}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-4">
        {/* Sticky Left Navigation */}
        <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Report Sections</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 text-xs">
              {SECTIONS.map((s) => (
                <a
                  key={s.id}
                  href={`#${s.id}`}
                  className="block rounded px-2 py-1 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                >
                  {s.label}
                </a>
              ))}
            </CardContent>
          </Card>

          {/* Delivery: Exports & Sharing Controls */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-1.5 text-sm">
                <Download className="h-4 w-4" aria-hidden="true" />
                Export Report
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {qaFailed ? (
                <label className="flex items-start gap-2 rounded border border-rose-200 bg-rose-50 p-2 text-rose-900">
                  <input
                    type="checkbox"
                    checked={allowDiagnosticExport}
                    onChange={(e) => setAllowDiagnosticExport(e.target.checked)}
                  />
                  <span>Acknowledge Failed QA Diagnostic Draft export</span>
                </label>
              ) : null}

              <div className="grid grid-cols-2 gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!canModify || exportBusy || (qaFailed && !allowDiagnosticExport)}
                  onClick={() => void handleExport("pdf")}
                >
                  PDF
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!canModify || exportBusy || (qaFailed && !allowDiagnosticExport)}
                  onClick={() => void handleExport("markdown")}
                >
                  Markdown
                </Button>
              </div>

              <div className="space-y-1.5 border-t pt-2">
                <select
                  aria-label="CSV export dataset"
                  className="h-8 w-full rounded border border-input bg-background px-2 text-xs"
                  value={csvDataset}
                  onChange={(e) => setCsvDataset(e.target.value)}
                >
                  {CSV_DATASETS.map((d) => (
                    <option key={d.key} value={d.key}>
                      {d.label}
                    </option>
                  ))}
                </select>
                <Button
                  size="sm"
                  variant="outline"
                  className="w-full"
                  disabled={!canModify || exportBusy || (qaFailed && !allowDiagnosticExport)}
                  onClick={() => void handleExport("csv")}
                >
                  Export CSV Table
                </Button>
              </div>

              {exportsList.length > 0 ? (
                <div className="space-y-1 border-t pt-2">
                  <p className="font-semibold text-slate-700">Export Log ({exportsList.length})</p>
                  {exportsList.slice(0, 3).map((ex) => (
                    <p key={ex.id} className="truncate font-mono text-[10px] text-muted-foreground">
                      {ex.export_format.toUpperCase()} · {ex.file_name}
                    </p>
                  ))}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-1.5 text-sm">
                <Share2 className="h-4 w-4" aria-hidden="true" />
                Workspace Sharing
              </CardTitle>
              <CardDescription className="text-[11px]">
                Restricted strictly to active members of {activeWorkspace.name}.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {canModify && members.length > 0 ? (
                <>
                  <select
                    aria-label="Workspace member to share with"
                    className="h-8 w-full rounded border border-input bg-background px-2 text-xs"
                    value={shareUserId}
                    onChange={(e) => setShareUserId(e.target.value)}
                  >
                    {members.map((m) => (
                      <option key={m.user_id} value={m.user_id}>
                        {m.full_name} ({m.role})
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Share access level"
                    className="h-8 w-full rounded border border-input bg-background px-2 text-xs"
                    value={shareAccess}
                    onChange={(e) => setShareAccess(e.target.value as "view" | "comment")}
                  >
                    <option value="view">View Only</option>
                    <option value="comment">View & Comment</option>
                  </select>
                  <Input
                    aria-label="Share note"
                    placeholder="Optional review note..."
                    className="h-8 text-xs"
                    value={shareNote}
                    onChange={(e) => setShareNote(e.target.value)}
                  />
                  <Button
                    size="sm"
                    className="w-full"
                    disabled={shareBusy}
                    onClick={() => void handleShare()}
                  >
                    Share with Member
                  </Button>
                </>
              ) : null}

              {shares.length > 0 ? (
                <div className="space-y-1.5 border-t pt-2">
                  {shares.map((s) => (
                    <div key={s.id} className="flex items-center justify-between gap-1">
                      <span className={s.is_revoked ? "text-muted-foreground line-through" : ""}>
                        {members.find((m) => m.user_id === s.shared_with_user_id)?.full_name ??
                          s.shared_with_user_id.slice(0, 8)}{" "}
                        ({s.access_level})
                      </span>
                      {!s.is_revoked && canModify ? (
                        <button
                          type="button"
                          onClick={() => void handleRevokeShare(s.id)}
                          aria-label="Revoke share"
                          className="text-rose-700 hover:text-rose-900"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : null}
            </CardContent>
          </Card>
        </aside>

        {/* Main 13-Section Report Body */}
        <div className="space-y-6 lg:col-span-3">
          {/* Section 1: Cover & Metadata */}
          <Card id="sec-cover">
            <CardHeader>
              <CardTitle>1. Cover & Provenance Metadata</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-3 text-xs sm:grid-cols-3">
              <div>
                <p className="text-muted-foreground">Generated At</p>
                <p className="font-medium">{formatDateTime(doc.cover.generated_at)}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Reporting Period</p>
                <p className="font-medium">{doc.cover.reporting_period ?? "Not specified"}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Content Hash</p>
                <p className="truncate font-mono">{report.active_version.content_hash}</p>
              </div>
            </CardContent>
          </Card>

          {/* Section 2: Executive Summary */}
          <Card id="sec-exec">
            <CardHeader>
              <CardTitle>2. Executive Summary</CardTitle>
              {doc.executive_summary.classification ? (
                <CardDescription>
                  Classification: <strong>{doc.executive_summary.classification}</strong>
                </CardDescription>
              ) : null}
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <p className="text-slate-800">{doc.executive_summary.overall_assessment}</p>
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-lg border p-3">
                  <h4 className="text-xs font-semibold uppercase text-emerald-800">
                    Key Strengths
                  </h4>
                  <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-700">
                    {doc.executive_summary.key_strengths.length > 0 ? (
                      doc.executive_summary.key_strengths.map((item, i) => <li key={i}>{item}</li>)
                    ) : (
                      <li className="text-muted-foreground">No strengths listed.</li>
                    )}
                  </ul>
                </div>
                <div className="rounded-lg border p-3">
                  <h4 className="text-xs font-semibold uppercase text-rose-800">
                    Key Weaknesses & Risks
                  </h4>
                  <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-700">
                    {[
                      ...doc.executive_summary.key_weaknesses,
                      ...doc.executive_summary.important_risks,
                    ].length > 0 ? (
                      [
                        ...doc.executive_summary.key_weaknesses,
                        ...doc.executive_summary.important_risks,
                      ].map((item, i) => <li key={i}>{item}</li>)
                    ) : (
                      <li className="text-muted-foreground">None highlighted.</li>
                    )}
                  </ul>
                </div>
              </div>
            </CardContent>
          </Card>

          {/* Section 3: Company Overview */}
          <Card id="sec-company">
            <CardHeader>
              <CardTitle>3. Company Overview</CardTitle>
            </CardHeader>
            <CardContent className="text-sm">
              {doc.company_overview.available ? (
                <div className="grid gap-3 text-xs sm:grid-cols-4">
                  <div>
                    <p className="text-muted-foreground">Company</p>
                    <p className="font-semibold">{doc.company_overview.company_name}</p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Sector / Industry</p>
                    <p className="font-medium">
                      {doc.company_overview.sector ?? "—"} / {doc.company_overview.industry ?? "—"}
                    </p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Exchange / Country</p>
                    <p className="font-medium">
                      {doc.company_overview.exchange ?? "—"} ({doc.company_overview.country ?? "—"})
                    </p>
                  </div>
                  <div>
                    <p className="text-muted-foreground">Primary Ticker</p>
                    <p className="font-mono font-semibold">{doc.company_overview.ticker ?? "—"}</p>
                  </div>
                </div>
              ) : (
                <p className="text-xs text-muted-foreground">
                  {doc.company_overview.omission_reason ??
                    "Company overview omitted from run scope."}
                </p>
              )}
            </CardContent>
          </Card>

          {/* Section 4: Industry & Market */}
          <Card id="sec-industry">
            <CardHeader>
              <CardTitle>4. Industry & Market Analysis</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              {doc.industry_and_market.available ? (
                <>
                  {doc.industry_and_market.growth_drivers.length > 0 ? (
                    <ul className="list-disc space-y-1 pl-4 text-xs text-slate-700">
                      {doc.industry_and_market.growth_drivers.map((d, i) => (
                        <li key={i}>{d}</li>
                      ))}
                    </ul>
                  ) : null}
                  <SparklineChartCard
                    title="Persisted Market Price Series"
                    subtitle="Normalized price observations attached to workspace security"
                    points={priceChartPoints}
                    unitLabel={doc.industry_and_market.price_series_currency ?? undefined}
                    emptyMessage="No persisted market price series available in this workspace."
                  />
                </>
              ) : (
                <p className="text-xs text-muted-foreground">
                  {doc.industry_and_market.omission_reason}
                </p>
              )}
            </CardContent>
          </Card>

          {/* Section 5: Financial Statement Analysis */}
          <Card id="sec-financials">
            <CardHeader>
              <CardTitle>5. Financial Statement Analysis</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {doc.financial_statements.available ? (
                <>
                  {doc.financial_statements.financial_ratios.length > 0 ? (
                    <div className="overflow-x-auto rounded border">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-50 text-muted-foreground">
                          <tr>
                            <th className="px-3 py-2">Ratio / Metric</th>
                            <th className="px-3 py-2 text-right">Value</th>
                            <th className="px-3 py-2">Unit / Currency</th>
                            <th className="px-3 py-2">Formula</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y">
                          {doc.financial_statements.financial_ratios.map((r, i) => (
                            <tr key={i}>
                              <td className="px-3 py-2 font-medium">
                                {String(r.metric_name ?? "Metric")}
                              </td>
                              <td className="px-3 py-2 text-right font-mono font-semibold">
                                {r.value !== null && r.value !== undefined
                                  ? String(r.value)
                                  : "N/A"}
                              </td>
                              <td className="px-3 py-2">
                                {`${String(r.unit ?? "")} ${String(r.currency ?? "")}`.trim() ||
                                  "—"}
                              </td>
                              <td className="px-3 py-2 font-mono text-[11px] text-muted-foreground">
                                {String(r.formula ?? "—")}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : null}

                  <SparklineChartCard
                    title="Persisted Financial Metrics Observations"
                    subtitle="Validated historical metrics retrieved from Phase 3/5 store"
                    points={histMetricPoints}
                    emptyMessage="No persisted historical financial metrics series found."
                  />
                </>
              ) : (
                <p className="text-xs text-muted-foreground">
                  {doc.financial_statements.omission_reason}
                </p>
              )}
            </CardContent>
          </Card>

          {/* Section 6: Risk Assessment */}
          <Card id="sec-risk">
            <CardHeader>
              <CardTitle>6. Risk Assessment</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {doc.risk_assessment.available ? (
                doc.risk_assessment.risk_register.map((r, i) => (
                  <div key={i} className="rounded border p-3">
                    <div className="flex items-center justify-between font-semibold">
                      <span className="capitalize">
                        {String(r.risk_category ?? "Risk").replaceAll("_", " ")}
                      </span>
                      <Badge variant="outline">{String(r.severity ?? "medium")}</Badge>
                    </div>
                    <p className="mt-1 text-slate-700">{String(r.description ?? "")}</p>
                  </div>
                ))
              ) : (
                <p className="text-muted-foreground">{doc.risk_assessment.omission_reason}</p>
              )}
            </CardContent>
          </Card>

          {/* Section 7: Portfolio Analysis */}
          <Card id="sec-portfolio">
            <CardHeader>
              <CardTitle>7. Portfolio Analysis</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              {doc.portfolio_analysis.applicable ? (
                <>
                  <p className="text-slate-700">
                    {doc.portfolio_analysis.diversification_assessment ??
                      "Portfolio diversification profile generated."}
                  </p>
                  <HorizontalBarBreakdown
                    title="Sector Exposure Breakdown"
                    entries={exposureBars}
                  />
                </>
              ) : (
                <p className="text-muted-foreground">{doc.portfolio_analysis.omission_reason}</p>
              )}
            </CardContent>
          </Card>

          {/* Section 8: Economic Context */}
          <Card id="sec-economic">
            <CardHeader>
              <CardTitle>8. Economic Context</CardTitle>
            </CardHeader>
            <CardContent className="text-xs">
              {doc.economic_context.available ? (
                <div className="grid gap-2 sm:grid-cols-2">
                  {doc.economic_context.economic_indicators.map((ind, i) => (
                    <div key={i} className="rounded border p-2.5">
                      <p className="font-semibold">{String(ind.indicator_code ?? "Indicator")}</p>
                      <p className="font-mono">
                        {String(ind.value ?? "N/A")} {String(ind.unit ?? "")} ·{" "}
                        {String(ind.observation_period ?? ind.observation_date ?? "")}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-muted-foreground">{doc.economic_context.omission_reason}</p>
              )}
            </CardContent>
          </Card>

          {/* Section 9: Investment Committee */}
          <Card id="sec-ic">
            <CardHeader>
              <CardTitle>9. Investment Committee Synthesis</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {doc.investment_committee.available ? (
                <>
                  <p className="text-sm text-slate-800">
                    {doc.investment_committee.executive_assessment}
                  </p>
                  {doc.investment_committee.cross_agent_conflicts.length > 0 ? (
                    <div className="rounded border border-amber-200 bg-amber-50 p-3">
                      <p className="font-semibold text-amber-900">
                        Cross-Agent Conflicts Preserved
                      </p>
                      <ul className="mt-1 list-disc pl-4 text-amber-950">
                        {doc.investment_committee.cross_agent_conflicts.map((c, i) => (
                          <li key={i}>{c}</li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                </>
              ) : (
                <p className="text-muted-foreground">{doc.investment_committee.omission_reason}</p>
              )}
            </CardContent>
          </Card>

          {/* Section 10: Key Findings with Clickable Evidence Drawer */}
          <Card id="sec-findings">
            <CardHeader>
              <CardTitle>10. Key Findings ({doc.key_findings.length})</CardTitle>
              <CardDescription>
                Inspect exact supporting evidence & calculation lineage for any finding.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {doc.key_findings.map((kf) => (
                <div key={kf.finding_id} className="space-y-2 rounded-lg border p-3.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">{kf.title}</span>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="outline" className="capitalize">
                        {kf.agent_type.replaceAll("_", " ")}
                      </Badge>
                      <QAStatusBadge status={kf.verification_status} />
                    </div>
                  </div>
                  <p className="text-slate-700">{kf.statement}</p>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <span className="text-[11px] text-muted-foreground">
                      Evidence: {kf.evidence_refs.length} · Calculations:{" "}
                      {kf.calculation_refs.length} · Period: {kf.reporting_period ?? "N/A"}
                    </span>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={findingLoading}
                      onClick={() => void handleInspectFinding(kf.finding_id)}
                    >
                      Inspect Evidence
                    </Button>
                  </div>
                </div>
              ))}

              {selectedFinding ? (
                <div className="space-y-2 rounded-lg border-2 border-slate-900 bg-slate-50 p-4 text-xs">
                  <div className="flex items-center justify-between">
                    <h4 className="font-bold text-slate-900">
                      Evidence Drawer: {selectedFinding.finding.title}
                    </h4>
                    <Button size="sm" variant="ghost" onClick={() => setSelectedFinding(null)}>
                      Close
                    </Button>
                  </div>
                  <p className="text-slate-700">{selectedFinding.finding.statement}</p>
                  <p className="font-mono text-[11px] text-muted-foreground">
                    Calculation IDs:{" "}
                    {selectedFinding.calculation_ids.length > 0
                      ? selectedFinding.calculation_ids.join(", ")
                      : "None"}
                  </p>
                  <div className="space-y-1.5 pt-1">
                    {selectedFinding.evidence_items.length === 0 ? (
                      <p className="text-muted-foreground">No attached evidence items.</p>
                    ) : (
                      selectedFinding.evidence_items.map((ev) => (
                        <div
                          key={ev.evidence_id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded border bg-white p-2"
                        >
                          <div>
                            <p className="font-semibold">{ev.title ?? ev.evidence_type}</p>
                            <p className="text-[11px] text-muted-foreground">
                              {ev.source_name ?? "Workspace Source"} · {ev.trust_tier ?? "tier"} ·{" "}
                              {ev.validation_status}
                            </p>
                          </div>
                          <Link href={`/evidence/${ev.evidence_id}`}>
                            <Button size="sm" variant="outline" className="gap-1">
                              Inspect Provenance
                              <ExternalLink className="h-3 w-3" aria-hidden="true" />
                            </Button>
                          </Link>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>

          {/* Section 11: Assumptions & Limitations */}
          <Card id="sec-assumptions">
            <CardHeader>
              <CardTitle>11. Assumptions, Limitations & Unresolved Gaps</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {doc.assumptions_and_limitations.limitations.map((lim, i) => (
                <p key={`lim-${i}`} className="text-slate-700">
                  • Limitation: {lim}
                </p>
              ))}
              {doc.assumptions_and_limitations.unresolved_questions.map((q, i) => (
                <p key={`q-${i}`} className="text-amber-900">
                  • Unresolved Gap: {q}
                </p>
              ))}
            </CardContent>
          </Card>

          {/* Section 12: Research QA */}
          <Card id="sec-qa">
            <CardHeader>
              <CardTitle>12. Research Quality Assurance (QA)</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="flex flex-wrap items-center gap-3">
                <QAStatusBadge status={doc.research_qa.qa_status} />
                <span>Verified: {doc.research_qa.verified_claims}</span>
                <span>Unsupported: {doc.research_qa.unsupported_claims}</span>
                <span>Contradicted: {doc.research_qa.contradicted_claims}</span>
                <span>Unverifiable: {doc.research_qa.unverifiable_claims}</span>
              </div>
              {doc.research_qa.quality_gate_results.map((gate, i) => (
                <div key={i} className="flex items-center justify-between rounded border p-2">
                  <span>{String(gate.gate_name ?? "Gate")}</span>
                  <Badge variant={gate.passed ? "default" : "destructive"}>
                    {gate.passed ? "PASS" : "FAIL"}
                  </Badge>
                </div>
              ))}
            </CardContent>
          </Card>

          {/* Section 13: Sources & Evidence Appendix */}
          <Card id="sec-appendix">
            <CardHeader>
              <CardTitle>
                13. Sources & Evidence Appendix ({doc.sources_and_evidence.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {doc.sources_and_evidence.length === 0 ? (
                <p className="text-muted-foreground">No external evidence records attached.</p>
              ) : (
                doc.sources_and_evidence.map((ev) => (
                  <div
                    key={ev.evidence_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded border p-2.5"
                  >
                    <div>
                      <p className="font-semibold">{ev.title ?? ev.evidence_type}</p>
                      <p className="text-muted-foreground">
                        {ev.source_name ?? ev.provider_code ?? "Registered Source"} · Trust{" "}
                        {ev.trust_tier ?? "—"} · {ev.validation_status}
                      </p>
                    </div>
                    <Link href={`/evidence/${ev.evidence_id}`}>
                      <Button size="sm" variant="outline">
                        Evidence Record
                      </Button>
                    </Link>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <FeedbackFormCard
            workspaceId={activeWorkspace.id}
            researchId={report.research_id}
            reportId={report.id}
          />
        </div>
      </div>
    </div>
  );
}

export default function ReportDetailPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <ReportViewerContent />
      </RequireAuth>
    </AppShell>
  );
}
