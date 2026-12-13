"use client";

import React from "react";
import { CheckCircle2, Clock, Loader2, ShieldAlert, SkipForward, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";

export interface DagTaskLike {
  id?: string;
  task_key?: string;
  agent_type: string;
  status: string;
  attempt_count?: number;
  started_at?: string | null;
  completed_at?: string | null;
  error_message?: string | null;
}

function statusIcon(status: string): React.JSX.Element {
  const s = status.toLowerCase();
  if (s === "completed" || s === "succeeded") {
    return <CheckCircle2 className="h-4 w-4 text-emerald-600" />;
  }
  if (s === "running") return <Loader2 className="h-4 w-4 animate-spin text-blue-600" />;
  if (s === "failed") return <XCircle className="h-4 w-4 text-rose-600" />;
  if (s === "skipped" || s === "cancelled") {
    return <SkipForward className="h-4 w-4 text-slate-500" />;
  }
  if (s === "retrying") return <ShieldAlert className="h-4 w-4 text-amber-600" />;
  return <Clock className="h-4 w-4 text-muted-foreground" />;
}

export function AgentDagGraph({
  tasks,
  onSelectTask,
}: {
  tasks: DagTaskLike[];
  onSelectTask?: (agentType: string) => void;
}): React.JSX.Element {
  if (tasks.length === 0) {
    return (
      <p className="text-xs text-muted-foreground">
        No execution graph nodes recorded for this run yet.
      </p>
    );
  }

  const tier1 = tasks.filter((t) =>
    ["market_research", "financial_statement", "economic_research"].includes(t.agent_type)
  );
  const tier2 = tasks.filter((t) => ["risk_analysis", "portfolio_analysis"].includes(t.agent_type));
  const tier3 = tasks.filter((t) => t.agent_type === "investment_committee");
  const extra = tasks.filter(
    (t) =>
      ![
        "market_research",
        "financial_statement",
        "economic_research",
        "risk_analysis",
        "portfolio_analysis",
        "investment_committee",
      ].includes(t.agent_type)
  );

  const stages = [
    { label: "Stage 1 · Primary Domain Research", nodes: tier1 },
    { label: "Stage 2 · Risk & Portfolio Synthesis", nodes: tier2 },
    { label: "Stage 3 · Investment Committee", nodes: tier3 },
    ...(extra.length > 0 ? [{ label: "Additional Agents", nodes: extra }] : []),
  ].filter((s) => s.nodes.length > 0);

  return (
    <div className="space-y-4">
      {stages.map((stage) => (
        <div key={stage.label} className="space-y-2">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            {stage.label}
          </p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {stage.nodes.map((task, idx) => (
              <button
                key={task.id ?? task.task_key ?? `${task.agent_type}-${idx}`}
                type="button"
                onClick={() => onSelectTask?.(task.agent_type)}
                className="flex flex-col justify-between rounded-lg border bg-card p-3 text-left transition-colors hover:border-primary/60 hover:bg-accent/30"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {statusIcon(task.status)}
                    <span className="text-xs font-semibold text-foreground">{task.agent_type}</span>
                  </div>
                  <Badge variant="outline" className="text-[10px] capitalize">
                    {task.status}
                  </Badge>
                </div>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground">
                  <span className="font-mono tabular-nums">
                    {task.started_at && task.completed_at
                      ? `${Math.max(
                          1,
                          Math.round(
                            new Date(task.completed_at).getTime() -
                              new Date(task.started_at).getTime()
                          )
                        )} ms`
                      : task.status}
                  </span>
                  {task.attempt_count && task.attempt_count > 1 ? (
                    <span className="text-amber-600">attempts: {task.attempt_count}</span>
                  ) : null}
                </div>
                {task.error_message ? (
                  <p className="mt-1.5 line-clamp-2 text-[11px] text-rose-600">
                    {task.error_message}
                  </p>
                ) : null}
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
