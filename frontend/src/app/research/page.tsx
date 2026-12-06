"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Archive, Pencil, Plus, RefreshCw, Search } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import {
  formatCategoryLabel,
  formatDateTime,
  QAStatusBadge,
  WorkflowStatusBadge,
} from "@/components/common/status-badges";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { listResearchRuns, rerunResearchRun, updateResearchRun } from "@/services/research";
import type { ResearchRun } from "@/types/research";

function ResearchListingContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [runs, setRuns] = useState<ResearchRun[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [qaFilter, setQaFilter] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadRuns = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const res = await listResearchRuns(activeWorkspace.id, {
        search: search.trim() || undefined,
        research_category: category || undefined,
        status: statusFilter || undefined,
        qa_status: qaFilter || undefined,
        include_archived: includeArchived,
        limit: 50,
      });
      setRuns(res.items);
      setTotal(res.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load research workflows");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, search, category, statusFilter, qaFilter, includeArchived]);

  useEffect(() => {
    void loadRuns();
  }, [loadRuns]);

  async function handleSaveTitle(runId: string): Promise<void> {
    if (!activeWorkspace || editTitle.trim().length < 2) return;
    setBusyId(runId);
    try {
      await updateResearchRun(activeWorkspace.id, runId, { title: editTitle.trim() });
      setEditingId(null);
      await loadRuns();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to rename research run");
    } finally {
      setBusyId(null);
    }
  }

  async function handleArchiveToggle(run: ResearchRun): Promise<void> {
    if (!activeWorkspace) return;
    setBusyId(run.id);
    try {
      await updateResearchRun(activeWorkspace.id, run.id, { is_archived: !run.is_archived });
      await loadRuns();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update archive state");
    } finally {
      setBusyId(null);
    }
  }

  async function handleRerun(run: ResearchRun): Promise<void> {
    if (!activeWorkspace) return;
    setBusyId(run.id);
    try {
      await rerunResearchRun(activeWorkspace.id, run.id, {
        reason: "Triggered updated iteration from Research Workspace",
      });
      await loadRuns();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to rerun research workflow");
    } finally {
      setBusyId(null);
    }
  }

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Select a Workspace</CardTitle>
          <CardDescription>
            Choose an active workspace before managing research runs.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Research Workflows</h1>
          <p className="text-sm text-muted-foreground">
            Filter, monitor, rename, archive, or iterate historical research runs ({total} total).
          </p>
        </div>
        <Link href="/research/new">
          <Button className="gap-1.5">
            <Plus className="h-4 w-4" aria-hidden="true" />
            New Research Workflow
          </Button>
        </Link>
      </div>

      <Card>
        <CardContent className="grid gap-3 pt-6 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search
              className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground"
              aria-hidden="true"
            />
            <Input
              aria-label="Search research workflows"
              placeholder="Search title or research query..."
              className="pl-8"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <select
            aria-label="Filter by research category"
            className="h-9 rounded-md border border-input bg-background px-3 text-sm"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="">All Categories</option>
            <option value="company_research">Company Research</option>
            <option value="financial_performance">Financial Performance</option>
            <option value="risk_analysis">Risk Analysis</option>
            <option value="portfolio_analysis">Portfolio Analysis</option>
            <option value="macroeconomic_research">Macroeconomic Research</option>
            <option value="comprehensive_investment_research">Comprehensive Research</option>
          </select>

          <select
            aria-label="Filter by workflow status"
            className="h-9 rounded-md border border-input bg-background px-3 text-sm"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All Statuses</option>
            <option value="completed">Completed</option>
            <option value="running">Running</option>
            <option value="queued">Queued</option>
            <option value="partially_completed">Partially Completed</option>
            <option value="failed">Failed</option>
            <option value="cancelled">Cancelled</option>
          </select>

          <div className="flex items-center gap-3">
            <select
              aria-label="Filter by QA status"
              className="h-9 flex-1 rounded-md border border-input bg-background px-3 text-sm"
              value={qaFilter}
              onChange={(e) => setQaFilter(e.target.value)}
            >
              <option value="">All QA</option>
              <option value="passed">QA Passed</option>
              <option value="passed_with_warnings">QA Warnings</option>
              <option value="failed">QA Failed</option>
            </select>
            <label className="flex items-center gap-1.5 whitespace-nowrap text-xs text-slate-700">
              <input
                type="checkbox"
                checked={includeArchived}
                onChange={(e) => setIncludeArchived(e.target.checked)}
              />
              Archived
            </label>
          </div>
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

      <div className="space-y-3">
        {loading ? (
          <Card>
            <CardContent className="py-8 text-center text-sm text-muted-foreground">
              Loading research workflows...
            </CardContent>
          </Card>
        ) : runs.length === 0 ? (
          <Card>
            <CardContent className="py-10 text-center text-sm text-muted-foreground">
              No research workflows match the selected filters.
            </CardContent>
          </Card>
        ) : (
          runs.map((run) => (
            <Card key={run.id} className={run.is_archived ? "opacity-75" : undefined}>
              <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4">
                <div className="min-w-0 flex-1 space-y-1">
                  {editingId === run.id ? (
                    <div className="flex items-center gap-2">
                      <Input
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        aria-label="Edit research title"
                        className="h-8 max-w-md"
                      />
                      <Button
                        size="sm"
                        disabled={busyId === run.id}
                        onClick={() => void handleSaveTitle(run.id)}
                      >
                        Save
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setEditingId(null)}>
                        Cancel
                      </Button>
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        href={`/research/${run.id}`}
                        className="font-semibold text-slate-900 hover:underline"
                      >
                        {run.title ?? run.query}
                      </Link>
                      {run.is_archived ? (
                        <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-700">
                          Archived
                        </span>
                      ) : null}
                      {run.parent_run_id ? (
                        <span className="rounded bg-blue-50 px-1.5 py-0.5 text-[10px] font-medium text-blue-700">
                          Iteration
                        </span>
                      ) : null}
                    </div>
                  )}

                  <p className="truncate text-xs text-muted-foreground">{run.query}</p>
                  <p className="text-xs text-slate-500">
                    {formatCategoryLabel(run.research_category)} · Created{" "}
                    {formatDateTime(run.created_at)}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <WorkflowStatusBadge status={run.status} />
                  <QAStatusBadge status={run.qa_status} />

                  {run.latest_report_id ? (
                    <Link href={`/reports/${run.latest_report_id}`}>
                      <Button variant="outline" size="sm">
                        Open Report v{run.latest_report_version ?? 1}
                      </Button>
                    </Link>
                  ) : (
                    <Link href={`/research/${run.id}`}>
                      <Button variant="outline" size="sm">
                        Inspect
                      </Button>
                    </Link>
                  )}

                  <Button
                    variant="ghost"
                    size="icon"
                    title="Rename research"
                    aria-label="Rename research"
                    onClick={() => {
                      setEditingId(run.id);
                      setEditTitle(run.title ?? run.query);
                    }}
                  >
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>

                  <Button
                    variant="ghost"
                    size="icon"
                    title="Create iteration rerun"
                    aria-label="Create iteration rerun"
                    disabled={busyId === run.id}
                    onClick={() => void handleRerun(run)}
                  >
                    <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>

                  <Button
                    variant="ghost"
                    size="icon"
                    title={run.is_archived ? "Unarchive research" : "Archive research"}
                    aria-label={run.is_archived ? "Unarchive research" : "Archive research"}
                    disabled={busyId === run.id}
                    onClick={() => void handleArchiveToggle(run)}
                  >
                    <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}

export default function ResearchListPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <ResearchListingContent />
      </RequireAuth>
    </AppShell>
  );
}
