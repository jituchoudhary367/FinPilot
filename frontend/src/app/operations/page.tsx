"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Activity, Cpu, Database, HardDrive, RefreshCw, Zap } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { AppShell } from "@/components/layout/app-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CardGridSkeleton } from "@/components/ui/skeleton";
import { getWorkspaceOperationsUsage, type WorkspaceOperationsUsage } from "@/services/operations";

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function OperationsContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [usage, setUsage] = useState<WorkspaceOperationsUsage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadUsage = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getWorkspaceOperationsUsage(activeWorkspace.id);
      setUsage(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load workspace usage metrics.");
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    void loadUsage();
  }, [loadUsage]);

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
          <CardDescription>Select a workspace to inspect operational telemetry.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const utilization = usage?.budget_utilization_pct ?? 0;
  const barColor =
    utilization >= 95 ? "bg-rose-600" : utilization >= 80 ? "bg-amber-500" : "bg-emerald-600";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Operations &amp; Cost Governance
          </h1>
          <p className="text-sm text-muted-foreground">
            Workspace-scoped 24-hour LLM token burn, MCP call volume, concurrency, &amp; storage
            quotas for <strong>{activeWorkspace.name}</strong>.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void loadUsage()} className="gap-1.5">
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh Telemetry
        </Button>
      </div>

      {error ? <Alert variant="destructive">{error}</Alert> : null}

      {utilization >= 80 ? (
        <Alert
          variant={utilization >= 95 ? "destructive" : "warning"}
          title={
            utilization >= 95
              ? "Daily LLM Token Budget Nearly Exhausted"
              : "Approaching Daily LLM Token Budget"
          }
        >
          Workspace has consumed {utilization.toFixed(1)}% of its 24-hour token allocation (
          {usage?.tokens_used_24h.toLocaleString("en-US")} /{" "}
          {usage?.daily_token_budget.toLocaleString("en-US")} tokens). New research runs are blocked
          with HTTP 429 once the budget reaches 100%.
        </Alert>
      ) : null}

      {loading && !usage ? (
        <CardGridSkeleton count={4} />
      ) : usage ? (
        <>
          <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Cpu className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                  24h LLM Tokens
                </CardDescription>
                <CardTitle className="font-mono text-2xl tabular-nums">
                  {usage.tokens_used_24h.toLocaleString("en-US")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Budget: {usage.daily_token_budget.toLocaleString("en-US")} ({utilization.toFixed(1)}
                %)
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Zap className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
                  24h MCP Calls
                </CardDescription>
                <CardTitle className="font-mono text-2xl tabular-nums">
                  {usage.mcp_calls_24h.toLocaleString("en-US")}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Governed external gateway invocations
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <Activity className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                  Active Research Runs
                </CardDescription>
                <CardTitle className="font-mono text-2xl tabular-nums">
                  {usage.active_research_runs} / {usage.workspace_concurrency_limit}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Workspace concurrency ceiling
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2">
                <CardDescription className="flex items-center gap-1.5">
                  <HardDrive className="h-3.5 w-3.5 text-slate-600" aria-hidden="true" />
                  Export Footprint
                </CardDescription>
                <CardTitle className="font-mono text-2xl tabular-nums">
                  {formatBytes(usage.export_storage_bytes)}
                </CardTitle>
              </CardHeader>
              <CardContent className="text-xs text-muted-foreground">
                Cumulative PDF, Markdown &amp; CSV exports
              </CardContent>
            </Card>
          </section>

          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Database className="h-4 w-4 text-primary" aria-hidden="true" />
                    24-Hour Token Budget Utilization
                  </CardTitle>
                  <CardDescription>
                    Lifetime workspace tokens used:{" "}
                    <strong className="font-mono tabular-nums">
                      {usage.tokens_used_total.toLocaleString("en-US")}
                    </strong>
                  </CardDescription>
                </div>
                <Badge variant="outline" className="font-mono tabular-nums">
                  {utilization.toFixed(2)}%
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-2">
              <div className="h-3 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className={`h-full rounded-full transition-all ${barColor}`}
                  style={{ width: `${Math.min(100, Math.max(1, utilization))}%` }}
                />
              </div>
              <div className="flex justify-between text-xs tabular-nums text-muted-foreground">
                <span>0 tokens</span>
                <span>{usage.daily_token_budget.toLocaleString("en-US")} daily cap</span>
              </div>
            </CardContent>
          </Card>
        </>
      ) : null}
    </div>
  );
}

export default function OperationsPage(): React.JSX.Element {
  return (
    <RequireAuth>
      <AppShell>
        <OperationsContent />
      </AppShell>
    </RequireAuth>
  );
}
