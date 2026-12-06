"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { FileText, Search } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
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
import { listReports } from "@/services/reports";
import type { ReportSummary } from "@/types/reports";

function ReportsListingContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [reports, setReports] = useState<ReportSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [qaFilter, setQaFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadReports = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const res = await listReports(activeWorkspace.id, {
        search: search.trim() || undefined,
        qa_status: qaFilter || undefined,
        limit: 50,
      });
      setReports(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, search, qaFilter]);

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
          <CardDescription>
            Select a workspace to browse generated research reports.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Research Reports</h1>
          <p className="text-sm text-muted-foreground">
            Versioned institutional deliverables generated strictly from verified research workflows
            ({total} total).
          </p>
        </div>
        <Link href="/research/new">
          <Button>New Research Workflow</Button>
        </Link>
      </div>

      <Card>
        <CardContent className="grid gap-3 pt-6 sm:grid-cols-3">
          <div className="relative sm:col-span-2">
            <Search
              className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              aria-label="Search research reports"
              placeholder="Filter reports by title or entity..."
              className="pl-8"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select
            aria-label="Filter reports by QA status"
            className="h-9 rounded-md border border-input bg-background px-3 text-sm"
            value={qaFilter}
            onChange={(e) => setQaFilter(e.target.value)}
          >
            <option value="">All QA Statuses</option>
            <option value="passed">QA Passed</option>
            <option value="passed_with_warnings">QA Warnings</option>
            <option value="failed">QA Failed (Diagnostic Draft)</option>
          </select>
        </CardContent>
      </Card>

      {error ? (
        <div
          className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
          role="alert"
        >
          {error}
        </div>
      ) : null}

      <div className="grid gap-3">
        {loading ? (
          <Card>
            <CardContent className="py-8 text-center text-sm text-muted-foreground">
              Loading research reports...
            </CardContent>
          </Card>
        ) : reports.length === 0 ? (
          <Card>
            <CardContent className="py-10 text-center text-sm text-muted-foreground">
              No reports found. Open any completed research workflow to generate a structured
              report.
            </CardContent>
          </Card>
        ) : (
          reports.map((rep) => (
            <Card key={rep.id}>
              <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <FileText className="h-4 w-4 text-slate-600" aria-hidden="true" />
                    <Link
                      href={`/reports/${rep.id}`}
                      className="font-semibold text-slate-900 hover:underline"
                    >
                      {rep.title}
                    </Link>
                    <Badge variant="outline">v{rep.latest_version}</Badge>
                    {!rep.is_approved_for_export ? (
                      <Badge variant="destructive">Diagnostic Draft Only</Badge>
                    ) : null}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {formatCategoryLabel(rep.research_category)}
                    {rep.entity_label ? ` · ${rep.entity_label}` : ""} · Updated{" "}
                    {formatDateTime(rep.updated_at)}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <QAStatusBadge status={rep.qa_status_snapshot} />
                  <Link href={`/reports/${rep.id}`}>
                    <Button variant="outline" size="sm">
                      Open Report
                    </Button>
                  </Link>
                </div>
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}

export default function ReportsListPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <ReportsListingContent />
      </RequireAuth>
    </AppShell>
  );
}
