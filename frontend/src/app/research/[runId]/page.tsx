"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  FileText,
  Play,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { FeedbackFormCard } from "@/components/common/feedback-modal";
import {
  formatCategoryLabel,
  formatDateTime,
  QAStatusBadge,
  WorkflowStatusBadge,
} from "@/components/common/status-badges";
import { AgentDagGraph } from "@/components/research/agent-dag-graph";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { TableSkeleton } from "@/components/ui/skeleton";
import { listResearchFeedback } from "@/services/quality";
import { generateReport } from "@/services/reports";
import {
  cancelResearchRun,
  getResearchRunDetail,
  getResearchStatusSummary,
  rerunResearchRun,
  retryResearchRun,
} from "@/services/research";
import type { QualityFeedbackRecord } from "@/types/quality";
import type { ResearchStatusSummary, WorkflowDetailResponse } from "@/types/research";

const TERMINAL_STATES = new Set(["completed", "partially_completed", "failed", "cancelled"]);
const MAX_POLL_ITERATIONS = 40;

function ResearchDetailContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const params = useParams<{ runId: string }>();
  const router = useRouter();
  const runId = params?.runId ?? "";

  const [detail, setDetail] = useState<WorkflowDetailResponse | null>(null);
  const [statusSummary, setStatusSummary] = useState<ResearchStatusSummary | null>(null);
  const [feedbackItems, setFeedbackItems] = useState<QualityFeedbackRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionBusy, setActionBusy] = useState(false);

  const pollCountRef = useRef(0);

  const loadFullDetail = useCallback(async () => {
    if (!activeWorkspace || !runId) return;
    try {
      const [d, s, fb] = await Promise.all([
        getResearchRunDetail(activeWorkspace.id, runId),
        getResearchStatusSummary(activeWorkspace.id, runId).catch(() => null),
        listResearchFeedback(activeWorkspace.id, runId).catch(() => ({ items: [] })),
      ]);
      setDetail(d);
      setStatusSummary(s);
      setFeedbackItems(fb.items);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load research workflow");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, runId]);

  useEffect(() => {
    setLoading(true);
    pollCountRef.current = 0;
    void loadFullDetail();
  }, [loadFullDetail]);

  // Bounded 2.5s status polling while workflow is non-terminal; stops immediately on terminal states.
  useEffect(() => {
    if (!activeWorkspace || !runId || !detail) return;
    if (TERMINAL_STATES.has(detail.run.status)) {
      return;
    }

    let timer: ReturnType<typeof setTimeout> | null = null;
    let disposed = false;

    const schedulePoll = () => {
      if (disposed || pollCountRef.current >= MAX_POLL_ITERATIONS) return;
      timer = setTimeout(async () => {
        if (typeof document !== "undefined" && document.hidden) {
          schedulePoll();
          return;
        }
        pollCountRef.current += 1;
        try {
          const summary = await getResearchStatusSummary(activeWorkspace.id, runId);
          if (disposed) return;
          setStatusSummary(summary);
          if (summary.is_terminal || TERMINAL_STATES.has(summary.status)) {
            await loadFullDetail();
            return;
          }
        } catch {
          // Allow clean exit if polling fails transiently; user can refresh manually.
          return;
        }
        schedulePoll();
      }, 2500);
    };

    schedulePoll();
    return () => {
      disposed = true;
      if (timer) clearTimeout(timer);
    };
  }, [activeWorkspace, runId, detail, loadFullDetail]);

  async function handleGenerateReport(): Promise<void> {
    if (!activeWorkspace || !runId || actionBusy) return;
    setActionBusy(true);
    setError(null);
    try {
      const rep = await generateReport(activeWorkspace.id, {
        research_id: runId,
        idempotency_key: `ui-${runId}`,
      });
      router.push(`/reports/${rep.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate research report");
      setActionBusy(false);
    }
  }

  async function handleRetry(): Promise<void> {
    if (!activeWorkspace || !runId || actionBusy) return;
    setActionBusy(true);
    try {
      const updated = await retryResearchRun(activeWorkspace.id, runId);
      setDetail(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to retry research workflow");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleCancel(): Promise<void> {
    if (!activeWorkspace || !runId || actionBusy) return;
    setActionBusy(true);
    try {
      const updated = await cancelResearchRun(activeWorkspace.id, runId);
      setDetail(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to cancel research workflow");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleRerun(): Promise<void> {
    if (!activeWorkspace || !runId || actionBusy) return;
    setActionBusy(true);
    try {
      const created = await rerunResearchRun(activeWorkspace.id, runId, {
        reason: "Analyst triggered updated iteration from workflow view",
      });
      router.push(`/research/${created.run.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to rerun workflow");
      setActionBusy(false);
    }
  }

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
          <CardDescription>Select a workspace to inspect research execution.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  if (loading && !detail) {
    return <TableSkeleton rows={6} />;
  }

  if (!detail) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Research Workflow Unavailable</CardTitle>
          <CardDescription>{error ?? "Could not locate requested workflow."}</CardDescription>
        </CardHeader>
        <CardContent>
          <Link href="/research">
            <Button variant="outline">Back to Research List</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const { run, plan, tasks, outputs, events } = detail;
  const activeTasks =
    statusSummary?.tasks && statusSummary.tasks.length > 0 ? statusSummary.tasks : tasks;
  const isTerminal = TERMINAL_STATES.has(statusSummary?.status ?? run.status);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link
            href="/research"
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            All Research Workflows
          </Link>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            {run.title ?? run.query}
          </h1>
          <p className="text-sm text-muted-foreground">{run.query}</p>
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <WorkflowStatusBadge status={statusSummary?.status ?? run.status} />
            <QAStatusBadge status={statusSummary?.qa_status ?? run.qa_status} />
            <Badge variant="outline">{formatCategoryLabel(run.research_category)}</Badge>
            {run.parent_run_id ? (
              <Link href={`/research/${run.parent_run_id}`}>
                <Badge variant="secondary">Parent Run</Badge>
              </Link>
            ) : null}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!isTerminal ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleCancel()}
              disabled={actionBusy}
            >
              <XCircle className="h-4 w-4" aria-hidden="true" />
              Cancel Run
            </Button>
          ) : null}

          {run.status === "failed" || run.status === "partially_completed" ? (
            <Button
              variant="outline"
              size="sm"
              onClick={() => void handleRetry()}
              disabled={actionBusy}
            >
              <Play className="h-4 w-4" aria-hidden="true" />
              Retry Failed Tasks
            </Button>
          ) : null}

          {isTerminal ? (
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void handleRerun()}
                disabled={actionBusy}
              >
                <RefreshCw className="h-4 w-4" aria-hidden="true" />
                Run Updated Iteration
              </Button>
              {run.latest_report_id ? (
                <Link href={`/reports/${run.latest_report_id}`}>
                  <Button size="sm" className="gap-1.5">
                    <FileText className="h-4 w-4" aria-hidden="true" />
                    View Research Report
                  </Button>
                </Link>
              ) : (
                <Button size="sm" onClick={() => void handleGenerateReport()} disabled={actionBusy}>
                  <FileText className="h-4 w-4" aria-hidden="true" />
                  {actionBusy ? "Generating..." : "Generate Report"}
                </Button>
              )}
            </>
          ) : null}
        </div>
      </div>

      {error ? (
        <div
          className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
          role="alert"
        >
          {error}
        </div>
      ) : null}

      {run.error_message ? (
        <Card className="border-rose-200 bg-rose-50/70">
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-sm text-rose-900">
              <AlertCircle className="h-4 w-4" aria-hidden="true" />
              Workflow Error ({run.error_category ?? "execution_error"})
            </CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-rose-900">{run.error_message}</CardContent>
        </Card>
      ) : null}

      {!isTerminal ? (
        <div
          className="rounded-lg border border-sky-200 bg-sky-50 px-4 py-2.5 text-xs text-sky-900"
          role="status"
        >
          Workflow is currently <strong>{statusSummary?.status ?? run.status}</strong> —
          auto-refreshing task progress ({statusSummary?.completed_steps ?? 0} of{" "}
          {statusSummary?.total_steps ?? activeTasks.length} steps finished).
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="text-base">Agent Execution Status &amp; Tasks</CardTitle>
            <CardDescription>
              Stage-by-stage orchestration DAG and individual agent execution telemetry.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5 overflow-x-auto">
            <AgentDagGraph tasks={activeTasks} />
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 font-medium">Agent</th>
                  <th className="px-3 py-2 font-medium">Status</th>
                  <th className="px-3 py-2 font-medium">Attempts</th>
                  <th className="px-3 py-2 font-medium">Timing / Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {activeTasks.map((t) => (
                  <tr key={t.id}>
                    <td className="px-3 py-2.5 font-medium capitalize text-slate-900">
                      {t.agent_type.replaceAll("_", " ")}
                      <span className="ml-1.5 font-mono text-[10px] text-muted-foreground">
                        ({t.task_key})
                      </span>
                    </td>
                    <td className="px-3 py-2.5">
                      <WorkflowStatusBadge status={t.status} />
                    </td>
                    <td className="px-3 py-2.5 font-mono">
                      {t.attempt_count}/{t.max_retries + 1}
                    </td>
                    <td className="px-3 py-2.5 text-muted-foreground">
                      {t.error_message
                        ? t.error_message
                        : t.completed_at
                          ? `Finished ${formatDateTime(t.completed_at)}`
                          : "Queued / Pending"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>

            {plan?.selected_agents && plan.selected_agents.length > 0 ? (
              <div className="mt-4 space-y-1.5 border-t pt-3">
                <p className="text-xs font-semibold text-slate-700">
                  Planner Agent Selection Notes
                </p>
                {plan.selected_agents.map((sel) => (
                  <p key={sel.agent_type} className="text-xs text-muted-foreground">
                    <span className="font-medium capitalize">
                      {sel.agent_type.replaceAll("_", " ")}
                    </span>{" "}
                    ({sel.status}): {sel.reason}
                  </p>
                ))}
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <ShieldCheck className="h-4 w-4 text-emerald-700" aria-hidden="true" />
              QA & Execution Summary
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Created</span>
              <span>{formatDateTime(run.created_at)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Completed</span>
              <span>{formatDateTime(run.completed_at)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Steps Executed</span>
              <span className="font-mono">{detail.workflow?.steps_executed ?? outputs.length}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Agent Outputs</span>
              <span className="font-mono">{outputs.length}</span>
            </div>
            <div className="pt-2">
              <Link href="/qa">
                <Button variant="outline" size="sm" className="w-full">
                  Open QA & Evaluation Console
                </Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>

      {outputs.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Validated Agent Outputs</CardTitle>
            <CardDescription>
              Summaries produced cleanly per specialized domain agent.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-2">
            {outputs.map((out) => (
              <div key={out.id} className="space-y-1.5 rounded-lg border bg-white p-3.5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold capitalize text-slate-900">
                    {out.agent_type.replaceAll("_", " ")} v{out.agent_version}
                  </span>
                  <span className="font-mono text-muted-foreground">
                    Confidence {(Number(out.confidence_score) * 100).toFixed(0)}%
                  </span>
                </div>
                <p className="text-slate-700">{out.summary}</p>
                <p className="text-[11px] text-muted-foreground">
                  {out.findings.length} findings · {out.evidence_refs.length} evidence links
                </p>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Orchestration Event Timeline</CardTitle>
          </CardHeader>
          <CardContent className="max-h-72 space-y-2 overflow-y-auto text-xs">
            {events.map((ev) => (
              <div key={ev.id} className="flex items-start justify-between gap-2 border-b pb-1.5">
                <div>
                  <span className="font-mono font-medium text-slate-800">{ev.event_type}</span>
                  <p className="text-muted-foreground">{ev.message}</p>
                </div>
                <span className="whitespace-nowrap text-[11px] text-slate-400">
                  #{ev.sequence_number}
                </span>
              </div>
            ))}
          </CardContent>
        </Card>

        <div className="space-y-4">
          <FeedbackFormCard
            workspaceId={activeWorkspace.id}
            researchId={run.id}
            reportId={run.latest_report_id}
            onSubmitted={(rec) => setFeedbackItems((prev) => [rec, ...prev])}
          />
          {feedbackItems.length > 0 ? (
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="text-sm">Recorded Analyst Feedback</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {feedbackItems.map((fb) => (
                  <div key={fb.id} className="rounded border p-2">
                    <div className="flex items-center justify-between font-medium">
                      <span className="capitalize">
                        {fb.feedback_category.replaceAll("_", " ")}
                      </span>
                      <Badge variant="outline">{fb.severity}</Badge>
                    </div>
                    <p className="mt-1 text-slate-700">{fb.comment}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export default function ResearchDetailPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <ResearchDetailContent />
      </RequireAuth>
    </AppShell>
  );
}
