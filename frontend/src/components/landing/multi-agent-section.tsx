"use client";

import React, { useState } from "react";
import { motion } from "motion/react";

const AGENTS = [
  {
    id: "market",
    name: "Market Research Agent",
    stage: "Tier 1 · Parallel",
    role: "Industry structure, competitive landscape, market developments, & catalysts.",
  },
  {
    id: "financial",
    name: "Financial Statement Agent",
    stage: "Tier 1 · Parallel",
    role: "Income, balance sheet, cash flow, ratio trends, & earnings quality observations.",
  },
  {
    id: "economic",
    name: "Economic Research Agent",
    stage: "Tier 1 · Parallel",
    role: "Interest rates, inflation, employment, GDP regimes, & macro sensitivities.",
  },
  {
    id: "risk",
    name: "Risk Analysis Agent",
    stage: "Tier 2 · Synthesis",
    role: "Financial, business concentration, market, regulatory, & macro risk assessment.",
  },
  {
    id: "portfolio",
    name: "Portfolio Analysis Agent",
    stage: "Tier 2 · Conditional",
    role: "Holdings weights, sector concentration, correlation, & exposure diagnostics.",
  },
  {
    id: "ic",
    name: "Investment Committee Agent",
    stage: "Tier 3 · Final Synthesis",
    role: "Synthesizes validated internal packages only — preserves bull, bear, & neutral cases.",
  },
];

export function MultiAgentSection(): React.JSX.Element {
  const [selectedId, setSelectedId] = useState("financial");
  const selected = AGENTS.find((a) => a.id === selectedId) ?? AGENTS[0]!;

  return (
    <section className="bg-[#FAF9F6] py-20 dark:bg-background sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="max-w-2xl space-y-3">
          <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
            Multi-Agent Intelligence
          </p>
          <h2 className="text-3xl font-semibold tracking-tight text-[#141517] dark:text-foreground sm:text-4xl">
            Coordinated domain specialists, never autonomous traders.
          </h2>
          <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground sm:text-base">
            A deterministic orchestrator schedules specialized agents according to workflow
            dependencies, collects structured findings, and routes outputs through QA before
            assembly.
          </p>
        </div>

        <div className="mt-12 rounded-xl border border-stone-200/90 bg-white p-6 dark:border-border dark:bg-card sm:p-8">
          {/* Central Orchestrator Node */}
          <div className="flex flex-col items-center">
            <div className="rounded-lg border border-[#115E3F]/40 bg-[#FAF9F6] px-5 py-3 text-center dark:border-emerald-500/40 dark:bg-background">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#115E3F] dark:text-emerald-400">
                Central Control Plane
              </p>
              <p className="mt-0.5 text-sm font-semibold text-[#141517] dark:text-foreground">
                Phase 6 Orchestrator &amp; DAG Scheduler
              </p>
            </div>

            {/* Subtle Animated Connection Hairlines */}
            <svg
              viewBox="0 0 800 56"
              className="hidden h-12 w-full max-w-4xl md:block"
              aria-hidden="true"
            >
              {[80, 210, 340, 460, 590, 720].map((x, i) => (
                <motion.path
                  key={x}
                  d={`M 400 0 C 400 28, ${x} 24, ${x} 56`}
                  fill="none"
                  stroke="#115E3F"
                  strokeOpacity="0.35"
                  strokeWidth="1.5"
                  strokeDasharray="4 4"
                  initial={{ pathLength: 0 }}
                  whileInView={{ pathLength: 1 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.8, delay: i * 0.06 }}
                />
              ))}
            </svg>
          </div>

          {/* Six Connected Agent Modules */}
          <div className="mt-6 grid gap-3 sm:grid-cols-2 md:mt-0 lg:grid-cols-3">
            {AGENTS.map((agent) => {
              const isSelected = agent.id === selectedId;
              return (
                <button
                  key={agent.id}
                  type="button"
                  onClick={() => setSelectedId(agent.id)}
                  className={`flex flex-col justify-between rounded-lg border p-4 text-left transition-all ${
                    isSelected
                      ? "shadow-xs border-[#115E3F] bg-[#FAF9F6] dark:border-emerald-500 dark:bg-background"
                      : "border-stone-200/80 bg-white hover:border-stone-300 dark:border-border dark:bg-card"
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-[10px] font-medium text-[#3B5978] dark:text-sky-400">
                        {agent.stage}
                      </span>
                      <span
                        className={`h-2 w-2 rounded-full ${
                          isSelected ? "bg-[#115E3F]" : "bg-stone-300 dark:bg-muted"
                        }`}
                      />
                    </div>
                    <p className="mt-1.5 text-sm font-semibold text-[#141517] dark:text-foreground">
                      {agent.name}
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                      {agent.role}
                    </p>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Consolidated Output Bar */}
          <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-lg border border-stone-200/80 bg-[#F4F3EF] px-5 py-4 dark:border-border dark:bg-muted/40">
            <div className="space-y-0.5">
              <p className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#115E3F] dark:text-emerald-400">
                Consolidated Output · {selected.name}
              </p>
              <p className="text-xs text-[#4B5058] dark:text-muted-foreground">
                Outputs validated schemas, explicit assumptions, limitations, and evidence IDs into
                the Phase 8 QA Collector.
              </p>
            </div>
            <span className="font-mono text-[11px] text-[#3B5978] dark:text-sky-400">
              No Autonomous Trading
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
