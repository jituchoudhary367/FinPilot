"use client";

import React, { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { AnimatePresence, motion } from "motion/react";

const WORKFLOW_STAGES = [
  {
    step: "01",
    title: "Research Request",
    subtitle: "Workspace-scoped objective & deterministic DAG plan",
    description:
      "The Phase 6 Workflow Planner validates target entities, workspace permissions, and token budgets, then constructs an explicit directed acyclic graph selecting only the required research agents.",
    artifact: "ResearchRun · WorkflowPlan (DAG)",
  },
  {
    step: "02",
    title: "Financial Data Acquisition",
    subtitle: "Centralized MCP Gateway & read-only tool enforcement",
    description:
      "All external queries route exclusively through the Phase 4 MCP Gateway. Approved read-only tools retrieve filings and series while recording execution logs, rate limits, and source attribution.",
    artifact: "MCPExecution · RawPayload (SHA-256)",
  },
  {
    step: "03",
    title: "Data Processing and Validation",
    subtitle: "Normalization, metric mapping, & Decimal math",
    description:
      "Phase 5 extracts raw facts, maps provider labels to canonical metrics, normalizes currencies and units without period mixing, and runs deterministic financial calculations.",
    artifact: "FinancialObservation · CalculationRecord",
  },
  {
    step: "04",
    title: "Specialized Agent Analysis",
    subtitle: "Concurrent domain execution under bounded context",
    description:
      "Independent agents run concurrently with immutable research contexts, never bypassing workspace isolation or receiving unrestricted credentials.",
    artifact: "AgentOutput · Structured Findings",
  },
  {
    step: "05",
    title: "Evidence and Quality Verification",
    subtitle: "Phase 8 guardrails, claim verification, & QA gates",
    description:
      "Every material numerical and factual claim is checked against Phase 5 records and source provenance. Policy violations or unsupported claims trigger WARN or FAIL gates.",
    artifact: "QAReport · ClaimVerification",
  },
  {
    step: "06",
    title: "Research Report Generation",
    subtitle: "Immutable 13-section assembly & SHA-256 export",
    description:
      "Phase 9 assembles versioned structured reports from validated agent outputs and exports auditable PDF, Markdown, and formula-safe CSV artifacts.",
    artifact: "ResearchReport · ExportChecksum",
  },
];

export function WorkflowSection(): React.JSX.Element {
  const [activeIndex, setActiveIndex] = useState(0);
  const sectionRef = useRef<HTMLElement | null>(null);
  const stepRefs = useRef<Array<HTMLButtonElement | null>>([]);

  useEffect(() => {
    if (
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      return;
    }

    gsap.registerPlugin(ScrollTrigger);
    const triggers: ScrollTrigger[] = [];

    stepRefs.current.forEach((el, idx) => {
      if (!el) return;
      const trig = ScrollTrigger.create({
        trigger: el,
        start: "top 65%",
        end: "bottom 35%",
        onEnter: () => setActiveIndex(idx),
        onEnterBack: () => setActiveIndex(idx),
      });
      triggers.push(trig);
    });

    return () => {
      triggers.forEach((t) => t.kill());
    };
  }, []);

  const active = WORKFLOW_STAGES[activeIndex] ?? WORKFLOW_STAGES[0]!;

  return (
    <section
      id="workflow"
      ref={sectionRef}
      className="border-y border-stone-200/80 bg-[#F4F3EF] py-20 dark:border-border dark:bg-muted/20 sm:py-28"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="max-w-2xl space-y-3">
          <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
            How FinPilot Works
          </p>
          <h2 className="text-3xl font-semibold tracking-tight text-[#141517] dark:text-foreground sm:text-4xl">
            A six-stage pipeline from inquiry to verified report.
          </h2>
          <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground sm:text-base">
            Scroll through or select any stage to inspect how FinPilot separates data acquisition,
            deterministic processing, agent synthesis, and quality verification.
          </p>
        </div>

        <div className="mt-12 grid gap-10 lg:grid-cols-12 lg:items-start">
          {/* Interactive Stage Sequence */}
          <div className="space-y-2 lg:col-span-6">
            {WORKFLOW_STAGES.map((stage, idx) => {
              const isActive = idx === activeIndex;
              return (
                <button
                  key={stage.step}
                  ref={(el) => {
                    stepRefs.current[idx] = el;
                  }}
                  type="button"
                  onClick={() => setActiveIndex(idx)}
                  aria-current={isActive ? "step" : undefined}
                  className={`flex w-full items-start gap-4 rounded-xl border px-4 py-4 text-left transition-all duration-200 ${
                    isActive
                      ? "border-[#115E3F]/50 bg-white shadow-sm dark:border-emerald-500/50 dark:bg-card"
                      : "border-transparent bg-transparent hover:border-stone-300/80 hover:bg-white/60 dark:hover:border-border dark:hover:bg-card/60"
                  }`}
                >
                  <span
                    className={`mt-0.5 font-mono text-xs font-semibold ${
                      isActive
                        ? "text-[#115E3F] dark:text-emerald-400"
                        : "text-[#4B5058] dark:text-muted-foreground"
                    }`}
                  >
                    {stage.step}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p
                      className={`text-sm font-semibold ${
                        isActive
                          ? "text-[#141517] dark:text-foreground"
                          : "text-[#4B5058] dark:text-muted-foreground"
                      }`}
                    >
                      {stage.title}
                    </p>
                    <p className="mt-0.5 text-xs text-[#4B5058]/80 dark:text-muted-foreground">
                      {stage.subtitle}
                    </p>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Sticky Stage Detail Panel */}
          <div className="lg:sticky lg:top-24 lg:col-span-6">
            <div className="rounded-xl border border-stone-200/90 bg-white p-7 shadow-sm dark:border-border dark:bg-card">
              <div className="flex items-center justify-between border-b border-stone-200/80 pb-4 dark:border-border">
                <span className="font-mono text-xs font-semibold text-[#115E3F] dark:text-emerald-400">
                  STAGE {active.step} OF 06
                </span>
                <span className="rounded border border-stone-200 bg-[#F4F3EF] px-2.5 py-0.5 font-mono text-[11px] text-[#3B5978] dark:border-border dark:bg-muted dark:text-sky-400">
                  {active.artifact}
                </span>
              </div>

              <AnimatePresence mode="wait">
                <motion.div
                  key={active.step}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.25, ease: "easeOut" }}
                  className="mt-6 space-y-4"
                >
                  <h3 className="text-2xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
                    {active.title}
                  </h3>
                  <p className="text-sm font-medium text-[#3B5978] dark:text-sky-400">
                    {active.subtitle}
                  </p>
                  <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                    {active.description}
                  </p>

                  <div className="pt-4">
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-stone-200 dark:bg-muted">
                      <div
                        className="h-full rounded-full bg-[#115E3F] transition-all duration-300"
                        style={{ width: `${((activeIndex + 1) / WORKFLOW_STAGES.length) * 100}%` }}
                      />
                    </div>
                  </div>
                </motion.div>
              </AnimatePresence>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
