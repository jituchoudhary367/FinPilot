"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";

import { useAuth } from "@/components/auth/auth-provider";
import { Button } from "@/components/ui/button";

interface ShowcaseView {
  id: string;
  label: string;
  route: string;
  headline: string;
  summary: string;
  metrics: Array<{ label: string; value: string }>;
  rows: Array<{ col1: string; col2: string; col3: string }>;
}

const SHOWCASE_VIEWS: ShowcaseView[] = [
  {
    id: "dashboard",
    label: "Executive Dashboard",
    route: "/overview",
    headline: "Workspace research runs, QA pass rates, & active DAGs at a glance",
    summary:
      "Track completed, queued, and attention-required research workflows scoped strictly to the active tenant workspace.",
    metrics: [
      { label: "Total Runs", value: "24" },
      { label: "QA Pass Rate", value: "94%" },
      { label: "Active DAGs", value: "2" },
    ],
    rows: [
      { col1: "Comprehensive Investment Memo", col2: "Completed", col3: "PASSED" },
      { col1: "Macro Rate Regime Sensitivity", col2: "Completed", col3: "PASSED_WITH_WARNINGS" },
      { col1: "Quarterly Working Capital Check", col2: "Running", col3: "PENDING" },
    ],
  },
  {
    id: "research",
    label: "Research Workspace",
    route: "/research",
    headline: "Four-step research wizard & live stage-by-stage DAG telemetry",
    summary:
      "Configure entity scope, inspect deterministic agent selection rationale, and monitor visibility-aware execution status.",
    metrics: [
      { label: "Categories", value: "6" },
      { label: "Retry Guard", value: "Bounded" },
      { label: "Polling", value: "Adaptive" },
    ],
    rows: [
      { col1: "Stage 1 · Market / Financial / Macro", col2: "Parallel", col3: "612 ms" },
      { col1: "Stage 2 · Risk & Portfolio", col2: "Dependent", col3: "420 ms" },
      { col1: "Stage 3 · Investment Committee", col2: "Validated Only", col3: "510 ms" },
    ],
  },
  {
    id: "financials",
    label: "Company Financial Analysis",
    route: "/financials",
    headline: "Normalized statements, canonical metrics, market & macro series",
    summary:
      "Browse Phase 5 verified income, balance sheet, and cash flow tables with strict unit, currency, and period tags.",
    metrics: [
      { label: "Arithmetic", value: "Decimal" },
      { label: "Periods", value: "Isolated" },
      { label: "Reconciled", value: "Yes" },
    ],
    rows: [
      { col1: "REVENUE (Annual · USD)", col2: "$14.18B", col3: "Reported" },
      { col1: "OPERATING_MARGIN", col2: "24.8%", col3: "Calculated" },
      { col1: "FREE_CASH_FLOW", col2: "$2.89B", col3: "Calculated" },
    ],
  },
  {
    id: "portfolio",
    label: "Portfolio Intelligence",
    route: "/portfolios",
    headline: "Holdings weights, concentration diagnostics, & exposure checks",
    summary:
      "Inspect portfolio holdings and launch conditional Portfolio Analysis runs without modifying live brokerage accounts.",
    metrics: [
      { label: "Top Sector", value: "31.4%" },
      { label: "Holdings", value: "18" },
      { label: "Trading", value: "Disabled" },
    ],
    rows: [
      { col1: "Enterprise Software", col2: "31.4% weight", col3: "Monitored" },
      { col1: "Semiconductors", col2: "22.8% weight", col3: "Within Cap" },
      { col1: "Treasury & Cash", col2: "14.2% weight", col3: "Liquidity Buffer" },
    ],
  },
  {
    id: "reports",
    label: "Research Reports",
    route: "/reports",
    headline: "Immutable 13-section reports with SHA-256 PDF, Markdown & CSV exports",
    summary:
      "Compare versions, inspect per-finding evidence drawers, share within workspace RBAC, and export formula-safe datasets.",
    metrics: [
      { label: "Sections", value: "13" },
      { label: "Formats", value: "PDF / MD / CSV" },
      { label: "Checksums", value: "SHA-256" },
    ],
    rows: [
      { col1: "Version v2 (Active)", col2: "PDF Exported", col3: "Checksum Verified" },
      { col1: "CSV · Financial Ratios", col2: "Formula Safe", col3: "Audited" },
      { col1: "Workspace Share", col2: "View Access", col3: "Owner Approved" },
    ],
  },
  {
    id: "qa",
    label: "Data Sources & QA",
    route: "/data-sources",
    headline: "Centralized MCP Gateway governance & Phase 8 QA evaluation harness",
    summary:
      "Approve or disable discovered read-only tools, monitor circuit breakers, and run benchmark regression suites.",
    metrics: [
      { label: "MCP Access", value: "Read-Only" },
      { label: "Schema Drift", value: "Re-Approve" },
      { label: "QA Gates", value: "Blocking" },
    ],
    rows: [
      { col1: "SEC EDGAR Adapter", col2: "Tier 1 Primary", col3: "Approved" },
      { col1: "FRED Macro Adapter", col2: "Tier 1 Primary", col3: "Approved" },
      { col1: "Phase 8 Benchmark Suite", col2: "Deterministic", col3: "PASSED" },
    ],
  },
];

export function ProductShowcaseSection(): React.JSX.Element {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState("dashboard");
  const current = SHOWCASE_VIEWS.find((v) => v.id === activeTab) ?? SHOWCASE_VIEWS[0]!;

  return (
    <section id="showcase" className="bg-[#FAF9F6] py-20 dark:bg-background sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div className="max-w-2xl space-y-3">
            <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
              Product Showcase
            </p>
            <h2 className="text-3xl font-semibold tracking-tight text-[#141517] dark:text-foreground sm:text-4xl">
              Explore every workbench surface.
            </h2>
          </div>
          <span className="font-mono text-xs text-[#4B5058] dark:text-muted-foreground">
            Illustrative Interface Previews
          </span>
        </div>

        {/* View Switcher Tabs */}
        <div
          role="tablist"
          aria-label="FinPilot product views"
          className="mt-8 flex flex-wrap gap-2 border-b border-stone-200/90 pb-4 dark:border-border"
        >
          {SHOWCASE_VIEWS.map((view) => {
            const active = view.id === activeTab;
            return (
              <button
                key={view.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveTab(view.id)}
                className={`rounded-lg px-3.5 py-2 text-xs font-medium transition-all ${
                  active
                    ? "bg-[#141517] text-white dark:bg-foreground dark:text-background"
                    : "border border-stone-200 bg-white text-[#4B5058] hover:text-[#141517] dark:border-border dark:bg-card dark:text-muted-foreground"
                }`}
              >
                {view.label}
              </button>
            );
          })}
        </div>

        {/* Coordinated Showcase Frame */}
        <div className="mt-6 rounded-xl border border-stone-200/90 bg-white p-6 shadow-sm dark:border-border dark:bg-card sm:p-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={current.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.24 }}
              className="grid gap-8 lg:grid-cols-12"
            >
              <div className="flex flex-col justify-between space-y-6 lg:col-span-5">
                <div className="space-y-3">
                  <span className="font-mono text-xs text-[#3B5978] dark:text-sky-400">
                    {current.route}
                  </span>
                  <h3 className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
                    {current.headline}
                  </h3>
                  <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                    {current.summary}
                  </p>
                </div>

                <div>
                  <Link href={user ? current.route : "/login"}>
                    <Button
                      variant="outline"
                      className="gap-1.5 border-stone-300 text-[#141517] hover:bg-stone-100 dark:border-border dark:text-foreground"
                    >
                      {user ? `Open ${current.label}` : "Sign In to Access View"}
                      <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  </Link>
                </div>
              </div>

              <div className="space-y-4 rounded-xl border border-stone-200/80 bg-[#FAF9F6] p-5 dark:border-border dark:bg-background lg:col-span-7">
                <div className="grid grid-cols-3 gap-3">
                  {current.metrics.map((m) => (
                    <div
                      key={m.label}
                      className="rounded-lg border border-stone-200/80 bg-white p-3 dark:border-border dark:bg-card"
                    >
                      <p className="text-[11px] text-[#4B5058] dark:text-muted-foreground">
                        {m.label}
                      </p>
                      <p className="mt-1 font-mono text-base font-semibold tabular-nums text-[#141517] dark:text-foreground">
                        {m.value}
                      </p>
                    </div>
                  ))}
                </div>

                <div className="divide-y divide-stone-200/80 rounded-lg border border-stone-200/80 bg-white dark:divide-border dark:border-border dark:bg-card">
                  {current.rows.map((row) => (
                    <div
                      key={row.col1}
                      className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs"
                    >
                      <span className="font-medium text-[#141517] dark:text-foreground">
                        {row.col1}
                      </span>
                      <div className="flex items-center gap-4 font-mono">
                        <span className="text-[#4B5058] dark:text-muted-foreground">
                          {row.col2}
                        </span>
                        <span className="text-[#115E3F] dark:text-emerald-400">{row.col3}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </section>
  );
}
