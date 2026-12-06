"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Play, ShieldAlert, ShieldCheck } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { formatDateTime, QAStatusBadge } from "@/components/common/status-badges";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  getQualityMetrics,
  listEvaluationDatasets,
  listEvaluationRuns,
  listGuardrailPolicies,
  listGuardrailViolations,
  listRegressionComparisons,
  runEvaluationSuite,
} from "@/services/quality";
import type {
  EvaluationDataset,
  EvaluationRun,
  GuardrailPolicy,
  GuardrailViolation,
  QualityMetrics,
  RegressionComparison,
} from "@/types/quality";

function QAConsoleContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [metrics, setMetrics] = useState<QualityMetrics | null>(null);
  const [policies, setPolicies] = useState<GuardrailPolicy[]>([]);
  const [violations, setViolations] = useState<GuardrailViolation[]>([]);
  const [datasets, setDatasets] = useState<EvaluationDataset[]>([]);
  const [evalRuns, setEvalRuns] = useState<EvaluationRun[]>([]);
  const [regressions, setRegressions] = useState<RegressionComparison[]>([]);
  const [loading, setLoading] = useState(true);
  const [runningKey, setRunningKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadConsole = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const [m, p, v, d, r, reg] = await Promise.all([
        getQualityMetrics(activeWorkspace.id).catch(() => null),
        listGuardrailPolicies(activeWorkspace.id).catch(() => ({ items: [] })),
        listGuardrailViolations(activeWorkspace.id).catch(() => ({ items: [] })),
        listEvaluationDatasets(activeWorkspace.id).catch(() => ({ items: [] })),
        listEvaluationRuns(activeWorkspace.id).catch(() => ({ items: [] })),
        listRegressionComparisons(activeWorkspace.id).catch(() => ({ items: [] })),
      ]);
      setMetrics(m);
      setPolicies(p.items);
      setViolations(v.items);
      setDatasets(d.items);
      setEvalRuns(r.items);
      setRegressions(reg.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load QA console");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    void loadConsole();
  }, [loadConsole]);

  async function handleRunBenchmark(datasetKey: string): Promise<void> {
    if (!activeWorkspace || runningKey) return;
    setRunningKey(datasetKey);
    setError(null);
    try {
      await runEvaluationSuite(activeWorkspace.id, { dataset_key: datasetKey });
      await loadConsole();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Evaluation run failed");
    } finally {
      setRunningKey(null);
    }
  }

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
        </CardHeader>
      </Card>
    );
  }

  const canRunEvals = ["owner", "admin", "member"].includes(activeWorkspace.current_user_role);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          QA, Guardrails & Evaluation Console
        </h1>
        <p className="text-sm text-muted-foreground">
          Monitor verification precision, active safety policies, violation audit logs, & curated
          benchmark regressions.
        </p>
      </div>

      {error ? (
        <div
          className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900"
          role="alert"
        >
          {error}
        </div>
      ) : null}

      {metrics ? (
        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Research QA Reports</CardDescription>
              <CardTitle className="text-2xl">{metrics.total_qa_reports}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Pass rate: {(metrics.qa_pass_rate * 100).toFixed(0)}%
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Claim Verification</CardDescription>
              <CardTitle className="text-2xl">{metrics.total_verified_claims}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Contradicted: {metrics.total_contradicted_claims} · Unsupported:{" "}
              {metrics.total_unsupported_claims}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Guardrail Violations</CardDescription>
              <CardTitle className="text-2xl">{metrics.guardrail_violation_count}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Blocked events: {metrics.guardrail_blocked_count}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Benchmark Evaluations</CardDescription>
              <CardTitle className="text-2xl">{metrics.evaluation_run_count}</CardTitle>
            </CardHeader>
            <CardContent className="text-xs text-muted-foreground">
              Latest pass rate:{" "}
              {metrics.latest_evaluation_pass_rate !== null
                ? `${(metrics.latest_evaluation_pass_rate * 100).toFixed(0)}%`
                : "N/A"}
            </CardContent>
          </Card>
        </section>
      ) : null}

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading QA & evaluation state...</p>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <ShieldCheck className="h-4 w-4 text-emerald-700" aria-hidden="true" />
                Curated Evaluation Benchmarks ({datasets.length})
              </CardTitle>
              <CardDescription>
                Execute reproducible agent verification suites against versioned financial cases.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {datasets.map((ds) => (
                <div key={ds.dataset_key} className="space-y-1.5 rounded-lg border p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">{ds.name}</span>
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={!canRunEvals || runningKey !== null}
                      onClick={() => void handleRunBenchmark(ds.dataset_key)}
                      className="gap-1"
                    >
                      <Play className="h-3 w-3" aria-hidden="true" />
                      {runningKey === ds.dataset_key ? "Running..." : "Run Suite"}
                    </Button>
                  </div>
                  <p className="text-muted-foreground">{ds.description}</p>
                  <p className="font-mono text-[11px] text-slate-500">
                    {ds.dataset_key} · v{ds.dataset_version} · {ds.case_count} cases
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">
                Recent Evaluation Runs ({evalRuns.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {evalRuns.length === 0 ? (
                <p className="text-muted-foreground">No evaluation runs recorded yet.</p>
              ) : (
                evalRuns.map((run) => (
                  <div key={run.id} className="rounded-lg border p-3">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{run.dataset_key}</span>
                      <QAStatusBadge status={run.hard_failure_count > 0 ? "failed" : "passed"} />
                    </div>
                    <p className="mt-1 text-muted-foreground">
                      Passed {run.passed_cases}/{run.total_cases} · Hard failures:{" "}
                      {run.hard_failure_count} · {formatDateTime(run.created_at)}
                    </p>
                  </div>
                ))
              )}

              {regressions.length > 0 ? (
                <div className="space-y-1.5 border-t pt-3">
                  <p className="font-semibold text-slate-800">Regression Comparisons</p>
                  {regressions.map((reg) => (
                    <div key={reg.id} className="rounded border p-2">
                      <div className="flex items-center justify-between">
                        <span>{reg.summary}</span>
                        <Badge variant={reg.regression_detected ? "destructive" : "default"}>
                          {reg.regression_detected ? "Regression" : "No Regression"}
                        </Badge>
                      </div>
                    </div>
                  ))}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base">Active Safety & Policy Guardrails</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {policies.map((pol) => (
                <div key={pol.id} className="rounded border p-2.5">
                  <div className="flex items-center justify-between font-semibold">
                    <span>{pol.policy_name}</span>
                    <Badge variant="outline">v{pol.policy_version}</Badge>
                  </div>
                  <p className="mt-1 text-muted-foreground">{pol.description}</p>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <ShieldAlert className="h-4 w-4 text-amber-700" aria-hidden="true" />
                Guardrail Violation Log ({violations.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {violations.length === 0 ? (
                <p className="text-muted-foreground">No guardrail violations recorded.</p>
              ) : (
                violations.slice(0, 10).map((v) => (
                  <div key={v.id} className="rounded border p-2.5">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold">{v.rule_code}</span>
                      <Badge variant={v.blocked ? "destructive" : "outline"}>{v.decision}</Badge>
                    </div>
                    <p className="mt-1 text-slate-700">{v.message}</p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function QAConsolePage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <QAConsoleContent />
      </RequireAuth>
    </AppShell>
  );
}
