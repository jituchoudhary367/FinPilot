"use client";

import React, { useRef } from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, FileText, Layers, ShieldCheck } from "lucide-react";
import { motion, useScroll, useTransform } from "motion/react";

import { useAuth } from "@/components/auth/auth-provider";
import { Button } from "@/components/ui/button";

const CHART_POINTS = "14,108 72,94 130,86 188,68 246,56 304,38 362,24";

export function HeroSection(): React.JSX.Element {
  const { user, loading } = useAuth();
  const containerRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start start", "end start"],
  });
  const dashboardY = useTransform(scrollYProgress, [0, 1], [0, 28]);
  const overlayY = useTransform(scrollYProgress, [0, 1], [0, -18]);

  return (
    <section
      ref={containerRef}
      className="relative overflow-hidden bg-[#FAF9F6] pb-20 pt-12 dark:bg-background sm:pb-28 sm:pt-20"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-stone-300/70 to-transparent dark:via-border"
      />

      <div className="mx-auto grid max-w-7xl items-center gap-14 px-5 sm:px-8 lg:grid-cols-12 lg:gap-12">
        {/* Editorial Left Column */}
        <div className="space-y-7 lg:col-span-6">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            className="shadow-2xs inline-flex items-center gap-2 rounded-full border border-stone-300/80 bg-white px-3 py-1 text-xs font-medium text-[#141517] dark:border-border dark:bg-card dark:text-foreground"
          >
            <span className="inline-block h-1.5 w-1.5 rounded-full bg-[#115E3F] dark:bg-emerald-400" />
            <span className="font-mono tracking-wide">Multi-Agent Financial Intelligence</span>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
            className="text-4xl font-semibold tracking-[-0.03em] text-[#141517] dark:text-foreground sm:text-5xl lg:text-[3.4rem] lg:leading-[1.06]"
          >
            Financial intelligence, with deeper reasoning.
          </motion.h1>

          <motion.p
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.16, ease: [0.22, 1, 0.36, 1] }}
            className="max-w-xl text-base leading-relaxed text-[#4B5058] dark:text-muted-foreground sm:text-lg"
          >
            Research companies, understand markets, evaluate portfolios and uncover financial
            insights through an evidence-grounded, multi-agent intelligence platform.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.24, ease: [0.22, 1, 0.36, 1] }}
            className="flex flex-wrap items-center gap-3 pt-1"
          >
            {loading ? null : (
              <Link href={user ? "/overview" : "/register"}>
                <Button
                  size="lg"
                  className="gap-2 rounded-lg bg-[#115E3F] px-6 text-white shadow-sm transition-all hover:bg-[#0D4A31]"
                >
                  Explore FinPilot
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </Link>
            )}
            <a href="#showcase">
              <Button
                size="lg"
                variant="outline"
                className="rounded-lg border-stone-300 bg-white px-6 text-[#141517] hover:bg-stone-100 dark:border-border dark:bg-card dark:text-foreground dark:hover:bg-muted"
              >
                Explore the Platform
              </Button>
            </a>
          </motion.div>

          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.5, delay: 0.34 }}
            className="grid grid-cols-3 gap-6 border-t border-stone-200/90 pt-6 dark:border-border"
          >
            <div>
              <p className="font-mono text-xl font-semibold tabular-nums text-[#141517] dark:text-foreground">
                6 Agents
              </p>
              <p className="mt-0.5 text-xs text-[#4B5058] dark:text-muted-foreground">
                Coordinated DAG execution
              </p>
            </div>
            <div>
              <p className="font-mono text-xl font-semibold tabular-nums text-[#115E3F] dark:text-emerald-400">
                13 Sections
              </p>
              <p className="mt-0.5 text-xs text-[#4B5058] dark:text-muted-foreground">
                Structured report synthesis
              </p>
            </div>
            <div>
              <p className="font-mono text-xl font-semibold tabular-nums text-[#141517] dark:text-foreground">
                QA Gated
              </p>
              <p className="mt-0.5 text-xs text-[#4B5058] dark:text-muted-foreground">
                Evidence-linked findings
              </p>
            </div>
          </motion.div>
        </div>

        {/* Layered Institutional Product Visualization */}
        <motion.div
          style={{ y: dashboardY }}
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65, delay: 0.14, ease: [0.22, 1, 0.36, 1] }}
          className="relative lg:col-span-6"
        >
          <div className="rounded-xl border border-stone-200/90 bg-white p-5 shadow-[0_20px_50px_-20px_rgba(20,21,23,0.12)] dark:border-border dark:bg-card">
            {/* Top Workspace Header */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200/80 pb-3.5 dark:border-border">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-[#115E3F] dark:text-emerald-400" />
                <span className="text-xs font-semibold tracking-tight text-[#141517] dark:text-foreground">
                  Institutional Research Workbench
                </span>
              </div>
              <span className="rounded border border-stone-200 bg-[#F4F3EF] px-2 py-0.5 font-mono text-[10px] text-[#4B5058] dark:border-border dark:bg-muted dark:text-muted-foreground">
                Illustrative Analytical View
              </span>
            </div>

            {/* Chart + Metrics Row */}
            <div className="mt-4 grid gap-4 sm:grid-cols-12">
              <div className="rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-3.5 dark:border-border dark:bg-background sm:col-span-7">
                <div className="flex items-baseline justify-between">
                  <div>
                    <p className="text-[11px] font-medium text-[#4B5058] dark:text-muted-foreground">
                      Operating Margin Trend (Normalized)
                    </p>
                    <p className="mt-0.5 font-mono text-lg font-semibold tabular-nums text-[#141517] dark:text-foreground">
                      24.8% <span className="text-xs font-normal text-[#115E3F]">+210 bps YoY</span>
                    </p>
                  </div>
                  <span className="font-mono text-[10px] text-[#3B5978] dark:text-sky-400">
                    FY20–FY25
                  </span>
                </div>

                <svg
                  viewBox="0 0 376 124"
                  className="mt-3 h-28 w-full"
                  role="img"
                  aria-label="Normalized operating margin progression preview"
                >
                  <line
                    x1="14"
                    y1="108"
                    x2="362"
                    y2="108"
                    stroke="currentColor"
                    className="text-stone-200 dark:text-border"
                    strokeWidth="1"
                  />
                  <line
                    x1="14"
                    y1="66"
                    x2="362"
                    y2="66"
                    stroke="currentColor"
                    strokeDasharray="3 3"
                    className="text-stone-200 dark:text-border"
                    strokeWidth="1"
                  />
                  <motion.polyline
                    fill="none"
                    stroke="#115E3F"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    points={CHART_POINTS}
                    initial={{ pathLength: 0, opacity: 0.3 }}
                    animate={{ pathLength: 1, opacity: 1 }}
                    transition={{ duration: 1.2, delay: 0.35, ease: "easeOut" }}
                  />
                  <circle cx="362" cy="24" r="3.5" fill="#115E3F" />
                </svg>
              </div>

              {/* Agent Execution Progress */}
              <div className="flex flex-col justify-between rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-3.5 dark:border-border dark:bg-background sm:col-span-5">
                <p className="text-[11px] font-medium text-[#4B5058] dark:text-muted-foreground">
                  Agent DAG Status
                </p>
                <div className="mt-2 space-y-2">
                  {[
                    { name: "Market Research", status: "Completed" },
                    { name: "Financials", status: "Completed" },
                    { name: "Risk & Portfolio", status: "Completed" },
                    { name: "Investment Comm.", status: "Verified" },
                  ].map((item) => (
                    <div key={item.name} className="flex items-center justify-between text-[11px]">
                      <span className="font-medium text-[#141517] dark:text-foreground">
                        {item.name}
                      </span>
                      <span className="inline-flex items-center gap-1 font-mono text-[10px] text-[#115E3F] dark:text-emerald-400">
                        <CheckCircle2 className="h-3 w-3" />
                        {item.status}
                      </span>
                    </div>
                  ))}
                </div>
                <div className="mt-3 border-t border-stone-200/80 pt-2 text-[10px] text-[#3B5978] dark:border-border dark:text-sky-400">
                  Phase 8 QA: PASSED
                </div>
              </div>
            </div>

            {/* Bottom Evidence & Portfolio Strip */}
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-lg border border-stone-200/80 bg-white p-3 dark:border-border dark:bg-card">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="inline-flex items-center gap-1.5 font-medium text-[#141517] dark:text-foreground">
                    <FileText className="h-3.5 w-3.5 text-[#3B5978]" />
                    Evidence-Backed Finding
                  </span>
                  <span className="font-mono text-[10px] text-[#115E3F] dark:text-emerald-400">
                    SEC 10-K · Tier 1
                  </span>
                </div>
                <p className="mt-1.5 text-xs leading-snug text-[#4B5058] dark:text-muted-foreground">
                  Gross margin expansion traced directly to normalized segment cost-of-revenue
                  disclosures.
                </p>
              </div>

              <div className="rounded-lg border border-stone-200/80 bg-white p-3 dark:border-border dark:bg-card">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-medium text-[#141517] dark:text-foreground">
                    Portfolio Concentration
                  </span>
                  <span className="font-mono text-[10px] tabular-nums text-[#3B5978] dark:text-sky-400">
                    Top Sector: 31.4%
                  </span>
                </div>
                <div className="mt-2.5 space-y-1.5">
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-stone-200 dark:bg-muted">
                    <div className="h-full w-[64%] rounded-full bg-[#115E3F]" />
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-stone-200 dark:bg-muted">
                    <div className="h-full w-[42%] rounded-full bg-[#3B5978]" />
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Layered Secondary Depth Card */}
          <motion.div
            style={{ y: overlayY }}
            className="mt-3 flex items-center justify-between rounded-lg border border-stone-200/90 bg-white px-4 py-2.5 shadow-sm dark:border-border dark:bg-card sm:ml-10"
          >
            <div className="flex items-center gap-2 text-xs">
              <ShieldCheck className="h-4 w-4 text-[#115E3F] dark:text-emerald-400" />
              <span className="font-medium text-[#141517] dark:text-foreground">
                Research Boundary Enforced
              </span>
            </div>
            <span className="font-mono text-[11px] text-[#4B5058] dark:text-muted-foreground">
              Read-only MCP · Deterministic Math
            </span>
          </motion.div>
        </motion.div>
      </div>
    </section>
  );
}
