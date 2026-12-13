"use client";

import React, { useState } from "react";
import { AlertTriangle, CheckCircle2, FileSearch, ShieldCheck } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";

interface EvidenceCase {
  id: string;
  claim: string;
  agent: string;
  sourceRef: string;
  lineage: string;
  calculation: string;
  qaStatus: "VERIFIED" | "PARTIALLY_VERIFIED";
  uncertainty: string;
}

const EVIDENCE_CASES: EvidenceCase[] = [
  {
    id: "margin",
    claim: "Operating margin expanded +210 bps YoY to 24.8% in FY2025.",
    agent: "Financial Statement Agent",
    sourceRef: "SEC EDGAR 10-K · Tier 1 Official Primary",
    lineage: "Raw XBRL tag OperatingIncomeLoss -> Canonical OPERATING_INCOME (USD, Annual)",
    calculation: "Decimal(3516.6) / Decimal(14180.0) = 0.2480 (Phase 5 Calculator v1)",
    qaStatus: "VERIFIED",
    uncertainty: "No period mismatch; annual audited figures reconciled cleanly.",
  },
  {
    id: "concentration",
    claim: "Single-region revenue concentration exceeds 42% of total enterprise billings.",
    agent: "Risk Analysis Agent",
    sourceRef: "FY2025 Geographic Segment Note · Tier 1 Filing",
    lineage: "Extracted Note 14 -> Verified Evidence Record #EV-104",
    calculation: "Segment ratio derived deterministically from disclosed regional subtotals.",
    qaStatus: "VERIFIED",
    uncertainty: "Forward customer churn elasticity remains unquantified in filings.",
  },
  {
    id: "macro-conflict",
    claim: "Inflation moderation supports margin stability despite divergent regional rate paths.",
    agent: "Economic Research Agent",
    sourceRef: "FRED CPI Series vs. Regional Central Bank Release",
    lineage: "Two primary macro series retrieved with distinct release dates",
    calculation: "No synthetic averaging; conflicting series preserved side by side.",
    qaStatus: "PARTIALLY_VERIFIED",
    uncertainty: "Conflicting policy outlook preserved explicitly per Phase 8 transparency rules.",
  },
];

export function EvidenceQualitySection(): React.JSX.Element {
  const [selectedId, setSelectedId] = useState("margin");
  const active = EVIDENCE_CASES.find((c) => c.id === selectedId) ?? EVIDENCE_CASES[0]!;

  return (
    <section className="border-y border-stone-200/80 bg-[#F4F3EF] py-20 dark:border-border dark:bg-muted/20 sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="max-w-2xl space-y-3">
          <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
            Evidence &amp; Research Quality
          </p>
          <h2 className="text-3xl font-semibold tracking-tight text-[#141517] dark:text-foreground sm:text-4xl">
            Every conclusion should have something behind it.
          </h2>
          <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground sm:text-base">
            Inspect how an illustrative FinPilot finding traces back to primary sources,
            deterministic calculations, QA verification status, and explicit uncertainty notes.
          </p>
        </div>

        <div className="mt-12 grid gap-8 lg:grid-cols-12">
          {/* Claim Selector */}
          <div className="space-y-3 lg:col-span-5">
            {EVIDENCE_CASES.map((item) => {
              const isSelected = item.id === selectedId;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedId(item.id)}
                  className={`w-full rounded-xl border p-4 text-left transition-all ${
                    isSelected
                      ? "border-[#115E3F] bg-white shadow-sm dark:border-emerald-500 dark:bg-card"
                      : "border-stone-200/80 bg-white/60 hover:bg-white dark:border-border dark:bg-card/50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[10px] font-medium text-[#3B5978] dark:text-sky-400">
                      {item.agent}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 font-mono text-[10px] font-semibold ${
                        item.qaStatus === "VERIFIED"
                          ? "text-[#115E3F] dark:text-emerald-400"
                          : "text-amber-700 dark:text-amber-400"
                      }`}
                    >
                      {item.qaStatus === "VERIFIED" ? (
                        <CheckCircle2 className="h-3 w-3" />
                      ) : (
                        <AlertTriangle className="h-3 w-3" />
                      )}
                      {item.qaStatus}
                    </span>
                  </div>
                  <p className="mt-2 text-sm font-medium leading-snug text-[#141517] dark:text-foreground">
                    {item.claim}
                  </p>
                </button>
              );
            })}
          </div>

          {/* Interactive Lineage Panel */}
          <div className="lg:col-span-7">
            <div className="rounded-xl border border-stone-200/90 bg-white p-6 shadow-sm dark:border-border dark:bg-card sm:p-7">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-200/80 pb-4 dark:border-border">
                <div className="flex items-center gap-2">
                  <FileSearch className="h-4 w-4 text-[#115E3F] dark:text-emerald-400" />
                  <span className="text-xs font-semibold text-[#141517] dark:text-foreground">
                    Claim Lineage &amp; QA Verification (Illustrative)
                  </span>
                </div>
                <span className="inline-flex items-center gap-1 rounded border border-stone-200 bg-[#FAF9F6] px-2.5 py-0.5 font-mono text-[10px] text-[#115E3F] dark:border-border dark:bg-background dark:text-emerald-400">
                  <ShieldCheck className="h-3 w-3" />
                  {active.qaStatus}
                </span>
              </div>

              <AnimatePresence mode="wait">
                <motion.div
                  key={active.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.22 }}
                  className="mt-5 space-y-4 text-xs"
                >
                  <div className="rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-3.5 dark:border-border dark:bg-background">
                    <p className="font-mono text-[10px] uppercase tracking-wider text-[#3B5978] dark:text-sky-400">
                      1 · Source Reference
                    </p>
                    <p className="mt-1 font-medium text-[#141517] dark:text-foreground">
                      {active.sourceRef}
                    </p>
                  </div>

                  <div className="rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-3.5 dark:border-border dark:bg-background">
                    <p className="font-mono text-[10px] uppercase tracking-wider text-[#3B5978] dark:text-sky-400">
                      2 · Financial Data Lineage
                    </p>
                    <p className="mt-1 font-mono text-[11px] text-[#141517] dark:text-foreground">
                      {active.lineage}
                    </p>
                  </div>

                  <div className="rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-3.5 dark:border-border dark:bg-background">
                    <p className="font-mono text-[10px] uppercase tracking-wider text-[#3B5978] dark:text-sky-400">
                      3 · Deterministic Calculation Transparency
                    </p>
                    <p className="mt-1 font-mono text-[11px] text-[#115E3F] dark:text-emerald-400">
                      {active.calculation}
                    </p>
                  </div>

                  <div className="rounded-lg border border-amber-200/80 bg-amber-50/50 p-3.5 dark:border-amber-900 dark:bg-amber-950/20">
                    <p className="font-mono text-[10px] uppercase tracking-wider text-amber-800 dark:text-amber-300">
                      4 · Uncertainty &amp; Conflict Disclosure
                    </p>
                    <p className="mt-1 text-[#141517] dark:text-foreground">{active.uncertainty}</p>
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
