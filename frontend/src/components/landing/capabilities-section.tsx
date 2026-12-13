"use client";

import React from "react";
import { motion } from "motion/react";

const RISK_PILLARS = [
  { pillar: "Financial & Leverage", level: "Low–Moderate", pct: 34 },
  { pillar: "Customer & Supplier Concentration", level: "Moderate", pct: 58 },
  { pillar: "Regulatory & Compliance", level: "Monitored", pct: 46 },
  { pillar: "Macro & Rate Sensitivity", level: "Moderate", pct: 52 },
];

const PORTFOLIO_BARS = [
  { sector: "Enterprise Software", weight: "31.4%", pct: 78 },
  { sector: "Semiconductors", weight: "22.8%", pct: 57 },
  { sector: "Healthcare", weight: "19.5%", pct: 49 },
  { sector: "Treasury & Cash", weight: "14.2%", pct: 35 },
];

export function CapabilitiesSection(): React.JSX.Element {
  return (
    <section id="capabilities" className="bg-[#FAF9F6] py-20 dark:bg-background sm:py-28">
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: 0.25 }}
          transition={{ duration: 0.5 }}
          className="max-w-2xl space-y-3"
        >
          <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
            Platform Capabilities
          </p>
          <h2 className="text-3xl font-semibold tracking-tight text-[#141517] dark:text-foreground sm:text-4xl">
            Six specialized disciplines in one governed workspace.
          </h2>
          <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground sm:text-base">
            Each analytical domain runs on validated records, explicit fiscal period boundaries, and
            structured schemas. Sample figures below are illustrative examples of platform views.
          </p>
        </motion.div>

        <div className="mt-14 space-y-8">
          {/* 1. Financial Statement Analysis — Wide Asymmetric Split with Mini Statement Table */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.5 }}
            className="grid items-center gap-8 rounded-xl border border-stone-200/90 bg-white p-6 dark:border-border dark:bg-card sm:p-8 lg:grid-cols-12"
          >
            <div className="space-y-3 lg:col-span-5">
              <span className="font-mono text-xs text-[#3B5978] dark:text-sky-400">
                01 · FINANCIAL STATEMENT ANALYSIS
              </span>
              <h3 className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
                Normalized statements without period or unit drift
              </h3>
              <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                Consumes Phase 5 validated income, balance sheet, and cash flow statements. Isolates
                annual versus quarterly filings, distinguishes total debt from total liabilities,
                and evaluates earnings quality against operating cash flow.
              </p>
            </div>
            <div className="overflow-x-auto rounded-lg border border-stone-200/80 bg-[#FAF9F6] dark:border-border dark:bg-background lg:col-span-7">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-stone-200/80 bg-[#F4F3EF] text-[#4B5058] dark:border-border dark:bg-muted dark:text-muted-foreground">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Canonical Metric (Illustrative)</th>
                    <th className="px-4 py-2.5 text-right font-medium">FY2024</th>
                    <th className="px-4 py-2.5 text-right font-medium">FY2025</th>
                    <th className="px-4 py-2.5 text-right font-medium">Origin</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200/70 font-mono tabular-nums dark:divide-border">
                  <tr>
                    <td className="px-4 py-2.5 font-sans font-medium text-[#141517] dark:text-foreground">
                      Revenue
                    </td>
                    <td className="px-4 py-2.5 text-right">$12.40B</td>
                    <td className="px-4 py-2.5 text-right text-[#115E3F] dark:text-emerald-400">
                      $14.18B
                    </td>
                    <td className="px-4 py-2.5 text-right text-[11px] text-[#3B5978]">Reported</td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2.5 font-sans font-medium text-[#141517] dark:text-foreground">
                      Operating Margin
                    </td>
                    <td className="px-4 py-2.5 text-right">22.7%</td>
                    <td className="px-4 py-2.5 text-right text-[#115E3F] dark:text-emerald-400">
                      24.8%
                    </td>
                    <td className="px-4 py-2.5 text-right text-[11px] text-[#3B5978]">
                      Calculated
                    </td>
                  </tr>
                  <tr>
                    <td className="px-4 py-2.5 font-sans font-medium text-[#141517] dark:text-foreground">
                      Free Cash Flow
                    </td>
                    <td className="px-4 py-2.5 text-right">$2.31B</td>
                    <td className="px-4 py-2.5 text-right text-[#115E3F] dark:text-emerald-400">
                      $2.89B
                    </td>
                    <td className="px-4 py-2.5 text-right text-[11px] text-[#3B5978]">
                      Calculated
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </motion.div>

          {/* 2. Market Intelligence & 3. Risk Analysis — Asymmetric 5 / 7 Split */}
          <div className="grid gap-8 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.5 }}
              className="flex flex-col justify-between rounded-xl border border-stone-200/90 bg-white p-6 dark:border-border dark:bg-card sm:p-7 lg:col-span-5"
            >
              <div className="space-y-2.5">
                <span className="font-mono text-xs text-[#3B5978] dark:text-sky-400">
                  02 · MARKET INTELLIGENCE
                </span>
                <h3 className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
                  Competitive positioning &amp; catalysts
                </h3>
                <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                  Synthesizes business models, peer dynamics, regulatory developments, and
                  bullish/bearish market drivers directly from approved disclosures.
                </p>
              </div>
              <div className="mt-6 rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-4 dark:border-border dark:bg-background">
                <div className="flex items-center justify-between font-mono text-[11px] text-[#4B5058] dark:text-muted-foreground">
                  <span>Relative Price / Series Trajectory</span>
                  <span className="text-[#115E3F] dark:text-emerald-400">Source Tagged</span>
                </div>
                <svg
                  viewBox="0 0 280 72"
                  className="mt-2 h-16 w-full"
                  role="img"
                  aria-label="Market intelligence trajectory"
                >
                  <polyline
                    fill="none"
                    stroke="#3B5978"
                    strokeWidth="1.5"
                    strokeDasharray="3 3"
                    points="8,54 64,49 120,51 176,44 232,42 272,39"
                  />
                  <polyline
                    fill="none"
                    stroke="#115E3F"
                    strokeWidth="2"
                    points="8,58 64,46 120,40 176,29 232,22 272,14"
                  />
                </svg>
              </div>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.5, delay: 0.08 }}
              className="flex flex-col justify-between rounded-xl border border-stone-200/90 bg-white p-6 dark:border-border dark:bg-card sm:p-7 lg:col-span-7"
            >
              <div className="space-y-2.5">
                <span className="font-mono text-xs text-[#3B5978] dark:text-sky-400">
                  03 · RISK ANALYSIS
                </span>
                <h3 className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
                  Structured multi-pillar risk taxonomy
                </h3>
                <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                  Combines financial leverage signals with upstream business, legal, regulatory, and
                  macro risks — flagging insufficient evidence explicitly rather than hiding gaps.
                </p>
              </div>
              <div className="mt-6 space-y-3 rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-4 dark:border-border dark:bg-background">
                {RISK_PILLARS.map((item) => (
                  <div key={item.pillar} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-[#141517] dark:text-foreground">
                        {item.pillar}
                      </span>
                      <span className="font-mono text-[11px] text-[#4B5058] dark:text-muted-foreground">
                        {item.level}
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-stone-200 dark:bg-muted">
                      <div
                        className="h-full rounded-full bg-[#3B5978]"
                        style={{ width: `${item.pct}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </motion.div>
          </div>

          {/* 4. Portfolio Analysis & 5. Economic Research — Reversed 7 / 5 Split */}
          <div className="grid gap-8 lg:grid-cols-12">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.5 }}
              className="flex flex-col justify-between rounded-xl border border-stone-200/90 bg-white p-6 dark:border-border dark:bg-card sm:p-7 lg:col-span-7"
            >
              <div className="space-y-2.5">
                <span className="font-mono text-xs text-[#3B5978] dark:text-sky-400">
                  04 · PORTFOLIO ANALYSIS
                </span>
                <h3 className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
                  Holdings concentration &amp; currency exposure
                </h3>
                <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                  Evaluates workspace portfolio weights, sector diversification, single-name
                  concentration, and currency mismatches when portfolio context is attached.
                </p>
              </div>
              <div className="mt-6 grid gap-3 sm:grid-cols-2">
                {PORTFOLIO_BARS.map((bar) => (
                  <div
                    key={bar.sector}
                    className="rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-3 dark:border-border dark:bg-background"
                  >
                    <div className="flex items-baseline justify-between text-xs">
                      <span className="font-medium text-[#141517] dark:text-foreground">
                        {bar.sector}
                      </span>
                      <span className="font-mono font-semibold tabular-nums text-[#115E3F] dark:text-emerald-400">
                        {bar.weight}
                      </span>
                    </div>
                    <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-stone-200 dark:bg-muted">
                      <div
                        className="h-full rounded-full bg-[#115E3F]"
                        style={{ width: `${bar.pct}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.5, delay: 0.08 }}
              className="flex flex-col justify-between rounded-xl border border-stone-200/90 bg-white p-6 dark:border-border dark:bg-card sm:p-7 lg:col-span-5"
            >
              <div className="space-y-2.5">
                <span className="font-mono text-xs text-[#3B5978] dark:text-sky-400">
                  05 · ECONOMIC RESEARCH
                </span>
                <h3 className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
                  Macro regimes &amp; primary series
                </h3>
                <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                  Tracks interest rates, inflation, employment, and GDP indicators across FRED,
                  World Bank, IMF, and RBI sources while guarding real vs. nominal distinctions.
                </p>
              </div>
              <div className="mt-6 grid grid-cols-2 gap-3 font-mono text-xs">
                {[
                  { label: "Policy Rate", val: "4.50%" },
                  { label: "Core CPI YoY", val: "2.8%" },
                  { label: "Real GDP", val: "2.3%" },
                  { label: "Series Status", val: "Revised" },
                ].map((m) => (
                  <div
                    key={m.label}
                    className="rounded-lg border border-stone-200/80 bg-[#FAF9F6] p-3 dark:border-border dark:bg-background"
                  >
                    <p className="font-sans text-[11px] text-[#4B5058] dark:text-muted-foreground">
                      {m.label}
                    </p>
                    <p className="mt-1 text-base font-semibold tabular-nums text-[#141517] dark:text-foreground">
                      {m.val}
                    </p>
                  </div>
                ))}
              </div>
            </motion.div>
          </div>

          {/* 6. Investment Committee Assessment — Full-Width Editorial Ledger */}
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.2 }}
            transition={{ duration: 0.5 }}
            className="grid items-center gap-8 rounded-xl border border-stone-200/90 bg-white p-6 dark:border-border dark:bg-card sm:p-8 lg:grid-cols-12"
          >
            <div className="space-y-3 lg:col-span-5">
              <span className="font-mono text-xs text-[#3B5978] dark:text-sky-400">
                06 · INVESTMENT COMMITTEE ASSESSMENT
              </span>
              <h3 className="text-xl font-semibold tracking-tight text-[#141517] dark:text-foreground">
                Cross-agent synthesis restricted to validated packages
              </h3>
              <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                By policy, the Investment Committee Agent synthesizes only validated upstream
                research outputs — balancing bullish, bearish, and neutral cases while preserving
                cross-agent disagreements.
              </p>
            </div>
            <div className="grid gap-3 sm:grid-cols-3 lg:col-span-7">
              <div className="rounded-lg border border-emerald-200/90 bg-emerald-50/50 p-4 dark:border-emerald-900 dark:bg-emerald-950/20">
                <p className="font-mono text-[11px] font-semibold text-[#115E3F] dark:text-emerald-400">
                  BULLISH CASE
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-[#141517] dark:text-foreground">
                  Cash conversion &amp; operating leverage backed by multi-year segment growth.
                </p>
              </div>
              <div className="rounded-lg border border-stone-200/90 bg-[#FAF9F6] p-4 dark:border-border dark:bg-background">
                <p className="font-mono text-[11px] font-semibold text-[#3B5978] dark:text-sky-400">
                  NEUTRAL / WATCH
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-[#141517] dark:text-foreground">
                  Macro rate sensitivity requires tracking next quarterly working capital delta.
                </p>
              </div>
              <div className="rounded-lg border border-rose-200/80 bg-rose-50/40 p-4 dark:border-rose-900 dark:bg-rose-950/20">
                <p className="font-mono text-[11px] font-semibold text-rose-700 dark:text-rose-400">
                  BEARISH CASE
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-[#141517] dark:text-foreground">
                  Supplier concentration and peer pricing pressure cap near-term multiple upside.
                </p>
              </div>
            </div>
          </motion.div>
        </div>
      </div>
    </section>
  );
}
