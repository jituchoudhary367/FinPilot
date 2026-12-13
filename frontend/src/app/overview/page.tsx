"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, Clock, FileText, FolderKanban, Plus } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import {
  formatCategoryLabel,
  formatDateTime,
  QAStatusBadge,
  WorkflowStatusBadge,
} from "@/components/common/status-badges";
import { AppShell } from "@/components/layout/app-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CardGridSkeleton } from "@/components/ui/skeleton";
import { listPortfolios } from "@/services/data";
import { getQualityMetrics } from "@/services/quality";
import { listReports } from "@/services/reports";
import { listResearchRuns } from "@/services/research";
import type { Portfolio } from "@/types/data";
import type { QualityMetrics } from "@/types/quality";
import type { ReportSummary } from "@/types/reports";
import type { ResearchRun } from "@/types/research";

function OverviewContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [runs, setRuns] = useState<ResearchRun[]>([]);
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [metrics, setMetrics] = useState<QualityMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeWorkspace) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.all([
      listResearchRuns(activeWorkspace.id, { limit: 100 }),
      listReports(activeWorkspace.id, { limit: 10 }),
      listPortfolios(activeWorkspace.id),
      getQualityMetrics(activeWorkspace.id).catch(() => null),
    ])
      .then(([runsRes, repRes, portRes, qm]) => {
        if (cancelled) return;
        setRuns(runsRes.items);
        setReports(repRes.items);
        setPortfolios(portRes.items);
        setMetrics(qm);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load workspace overview");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeWorkspace]);

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Workspace Selected</CardTitle>
          <CardDescription>
            Create or select a workspace to begin financial research.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link href="/workspaces">
            <Button>Manage Workspaces</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const totalRuns = runs.length;
  const completedRuns = runs.filter((r) => r.status === "completed").length;
  const activeRuns = runs.filter((r) =>
    ["created", "planned", "queued", "running"].includes(r.status)
  ).length;
  const failedOrAttention = runs.filter(
    (r) =>
      r.status === "failed" ||
      r.status === "partially_completed" ||
      (r.qa_status ?? "").toLowerCase() === "failed"
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Research Overview
          </h1>
          <p className="text-sm text-muted-foreground">
            Workspace: <strong>{activeWorkspace.name}</strong> · Role:{" "}
            <span className="capitalize">{activeWorkspace.current_user_role}</span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/research/new">
            <Button className="gap-1.5">
              <Plus className="h-4 w-4" aria-hidden="true" />
              New Research
            </Button>
          </Link>
          <Link href="/reports">
            <Button variant="outline">Browse Reports</Button>
          </Link>
        </div>
      </div>

      {error ? <Alert variant="destructive">{error}</Alert> : null}

      {loading ? (
        <CardGridSkeleton count={4} />
      ) : (
        <section
          aria-label="Workspace research summary"
          className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Total Research Runs</CardDescription>
              <CardTitle className="text-2xl">{loading ? "—" : totalRuns}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Scoped strictly to {activeWorkspace.name}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                Completed Runs
              </CardDescription>
              <CardTitle className="text-2xl">{loading ? "—" : completedRuns}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              {metrics
                ? `QA pass rate: ${(metrics.qa_pass_rate * 100).toFixed(0)}% across ${metrics.total_qa_reports} evaluations`
                : "Validated end-to-end workflows"}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription className="flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-sky-600" aria-hidden="true" />
                In Progress
              </CardDescription>
              <CardTitle className="text-2xl">{loading ? "—" : activeRuns}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Queued or executing multi-agent DAGs
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription className="flex items-center gap-1.5">
                <AlertTriangle className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                Failed / Attention Needed
              </CardDescription>
              <CardTitle className="text-2xl">{loading ? "—" : failedOrAttention}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Runs with execution errors or failed QA gates
            </CardContent>
          </Card>
        </section>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="text-base">Recent Research Workflows</CardTitle>
              <CardDescription>
                Click any run to inspect agent traces, QA, or reports.
              </CardDescription>
            </div>
            <Link href="/research">
              <Button variant="ghost" size="sm">
                View All
              </Button>
            </Link>
          </CardHeader>
          <CardContent>
            {loading ? (
              <p className="text-sm text-muted-foreground">Loading research workflows...</p>
            ) : runs.length === 0 ? (
              <div className="rounded-lg border border-dashed p-6 text-center text-sm text-muted-foreground">
                <p>No research workflows yet in this workspace.</p>
                <Link href="/research/new" className="mt-3 inline-block">
                  <Button size="sm">Create Your First Research Workflow</Button>
                </Link>
              </div>
            ) : (
              <div className="divide-y">
                {runs.slice(0, 6).map((run) => (
                  <div
                    key={run.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div className="min-w-0 flex-1">
                      <Link
                        href={`/research/${run.id}`}
                        className="font-medium text-foreground hover:underline"
                      >
                        {run.title ?? run.query}
                      </Link>
                      <p className="mt-0.5 truncate text-xs text-muted-foreground">
                        {formatCategoryLabel(run.research_category)} ·{" "}
                        {formatDateTime(run.created_at)}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <WorkflowStatusBadge status={run.status} />
                      <QAStatusBadge status={run.qa_status} />
                      {run.latest_report_id ? (
                        <Link href={`/reports/${run.latest_report_id}`}>
                          <Button variant="outline" size="sm">
                            Report v{run.latest_report_version ?? 1}
                          </Button>
                        </Link>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <FileText className="h-4 w-4 text-primary" aria-hidden="true" />
                Recent Reports
              </CardTitle>
              <CardDescription>Versioned structured research deliverables</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {reports.length === 0 ? (
                <p className="text-xs text-muted-foreground">No generated reports yet.</p>
              ) : (
                reports.slice(0, 4).map((rep) => (
                  <div key={rep.id} className="rounded-md border p-2.5 text-xs">
                    <Link
                      href={`/reports/${rep.id}`}
                      className="font-semibold text-foreground hover:underline"
                    >
                      {rep.title}
                    </Link>
                    <div className="mt-1.5 flex items-center justify-between">
                      <span className="text-muted-foreground">v{rep.latest_version}</span>
                      <QAStatusBadge status={rep.qa_status_snapshot} />
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <FolderKanban className="h-4 w-4 text-primary" aria-hidden="true" />
                Workspace Portfolios
              </CardTitle>
              <CardDescription>{portfolios.length} registered portfolios</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {portfolios.length === 0 ? (
                <p className="text-muted-foreground">No portfolios registered yet.</p>
              ) : (
                portfolios.slice(0, 3).map((p) => (
                  <div
                    key={p.id}
                    className="flex items-center justify-between rounded border px-2.5 py-2"
                  >
                    <span className="font-medium">{p.name}</span>
                    <span className="font-mono text-muted-foreground">{p.base_currency}</span>
                  </div>
                ))
              )}
              <Link href="/portfolios" className="block pt-1">
                <Button variant="outline" size="sm" className="w-full">
                  Explore Portfolios
                </Button>
              </Link>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function OverviewPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <OverviewContent />
      </RequireAuth>
    </AppShell>
  );
}
