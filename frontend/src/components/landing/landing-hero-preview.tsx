"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, FileCheck2, Loader2, ShieldCheck, Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";

interface PipelineStep {
  id: string;
  stage: string;
  agent: string;
  source: string;
  metric: string;
  detail: string;
}

const PIPELINE_STEPS: PipelineStep[] = [
  {
    id: "market",
    stage: "Stage 1 · Parallel Research",
    agent: "Market Research Agent",
    source: "SEC EDGAR 10-K · Tier 1",
    metric: "Competitive Moat & Segment Mix",
    detail: "Extracted product segments, pricing power, and peer disclosures with 14 citations.",
  },
  {
    id: "financial",
    stage: "Stage 1 · Parallel Research",
    agent: "Financial Statement Agent",
    source: "Phase 5 Normalized Ledger",
    metric: "Op. Margin 28.4% · FCF $14.2B",
    detail: "Verified YoY revenue growth, working capital deltas, and debt-to-equity ratios.",
  },
  {
    id: "economic",
    stage: "Stage 1 · Parallel Research",
    agent: "Economic Research Agent",
    source: "FRED & IMF Series · Tier 1",
    metric: "Real Rate Sensitivity: Low",
    detail: "Correlated CPI, Fed Funds trajectory, and regional FX exposure across FY2025.",
  },
  {
    id: "risk",
    stage: "Stage 2 · Cross-Agent Synthesis",
    agent: "Risk & Portfolio Agent",
    source: "Phase 5 + Upstream Findings",
    metric: "Concentration Risk: Moderate",
    detail: "Evaluated supplier dependency, regulatory exposure, and portfolio correlation.",
  },
  {
    id: "committee",
    stage: "Stage 3 · QA & Delivery",
    agent: "Investment Committee + Phase 8 QA",
    source: "Internal Validated Package",
    metric: "QA Gate: PASSED · 0 Fabrications",
    detail: "Assembled 13-section research memo with SHA-256 verified PDF & CSV exports.",
  },
];

export function LandingHeroPreview(): React.JSX.Element {
  const [activeIdx, setActiveIdx] = useState(0);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const timer = setInterval(() => {
      setActiveIdx((prev) => (prev + 1) % PIPELINE_STEPS.length);
    }, 2800);
    return () => clearInterval(timer);
  }, [paused]);

  const active = PIPELINE_STEPS[activeIdx] ?? PIPELINE_STEPS[0]!;

  return (
    <div
      className="animate-finpilot-float relative overflow-hidden rounded-2xl border bg-card/95 p-5 shadow-2xl backdrop-blur"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
    >
      <div className="flex items-center justify-between border-b pb-3">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-2.5 w-2.5 animate-pulse rounded-full bg-emerald-500" />
          <span className="font-mono text-xs font-semibold text-foreground">
            orchestrator://comprehensive-research
          </span>
        </div>
        <Badge variant="outline" className="gap-1 font-mono text-[10px]">
          <ShieldCheck className="h-3 w-3 text-emerald-600" />
          QA GATED
        </Badge>
      </div>

      <div className="mt-4 space-y-2">
        {PIPELINE_STEPS.map((step, idx) => {
          const isCurrent = idx === activeIdx;
          const isDone = idx < activeIdx;
          return (
            <button
              key={step.id}
              type="button"
              onClick={() => setActiveIdx(idx)}
              className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left transition-all duration-300 ${
                isCurrent
                  ? "border-primary/60 bg-primary/5 shadow-sm"
                  : isDone
                    ? "border-emerald-500/30 bg-emerald-500/5"
                    : "border-border/70 bg-background/60 opacity-75 hover:opacity-100"
              }`}
            >
              <div className="flex items-center gap-2.5">
                {isDone ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                ) : isCurrent ? (
                  <Loader2 className="h-4 w-4 shrink-0 animate-spin text-primary" />
                ) : (
                  <Cpu className="h-4 w-4 shrink-0 text-muted-foreground" />
                )}
                <div>
                  <p className="text-xs font-semibold text-foreground">{step.agent}</p>
                  <p className="font-mono text-[10px] text-muted-foreground">{step.source}</p>
                </div>
              </div>
              <span className="hidden font-mono text-[11px] font-medium tabular-nums text-foreground sm:inline">
                {step.metric}
              </span>
            </button>
          );
        })}
      </div>

      <div className="mt-4 rounded-xl border bg-muted/40 p-3.5 transition-all duration-300">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-primary">
            <Sparkles className="h-3.5 w-3.5" />
            {active.stage}
          </span>
          <span className="inline-flex items-center gap-1 font-mono text-[10px] text-emerald-600">
            <FileCheck2 className="h-3 w-3" />
            Evidence Linked
          </span>
        </div>
        <p className="mt-1.5 text-xs leading-relaxed text-foreground">{active.detail}</p>
        <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-muted">
          <div
            className="animate-finpilot-flow h-full rounded-full bg-gradient-to-r from-primary via-emerald-500 to-primary transition-all duration-500"
            style={{ width: `${((activeIdx + 1) / PIPELINE_STEPS.length) * 100}%` }}
          />
        </div>
      </div>
    </div>
  );
}
