"use client";

import React from "react";
import { motion } from "motion/react";

const PRINCIPLES = [
  {
    number: "01",
    title: "Evidence before conclusions",
    body: "Every material factual claim, metric, and qualitative thesis must reference a workspace-scoped source record, retrieval timestamp, and underlying filing or indicator series.",
  },
  {
    number: "02",
    title: "Deterministic calculations wherever applicable",
    body: "Financial statements, unit conversions, currency alignments, and core ratios are computed with exact Decimal arithmetic in the processing engine — never guessed by an LLM.",
  },
  {
    number: "03",
    title: "Transparent reasoning and research quality controls",
    body: "Missing observations remain explicitly unavailable rather than zero-filled, conflicting sources stay preserved, and Phase 8 QA gates validate outputs before delivery.",
  },
];

export function TrustPhilosophySection(): React.JSX.Element {
  return (
    <section
      id="philosophy"
      className="border-y border-stone-200/80 bg-[#F4F3EF] py-20 dark:border-border dark:bg-muted/20 sm:py-28"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="grid gap-12 lg:grid-cols-12 lg:gap-16">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
            className="space-y-4 lg:col-span-5"
          >
            <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
              Research Philosophy
            </p>
            <h2 className="text-3xl font-semibold tracking-tight text-[#141517] dark:text-foreground sm:text-4xl">
              Better decisions begin with better research.
            </h2>
            <p className="text-base leading-relaxed text-[#4B5058] dark:text-muted-foreground">
              Institutional analysis demands verifiable provenance, mathematical discipline, and
              explicit disclosure of uncertainty. FinPilot is engineered as a research workbench,
              not an autonomous trading black box.
            </p>
          </motion.div>

          <div className="divide-y divide-stone-300/80 border-t border-stone-300/80 dark:divide-border dark:border-border lg:col-span-7">
            {PRINCIPLES.map((item, idx) => (
              <motion.div
                key={item.number}
                initial={{ opacity: 0, y: 14 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.45, delay: idx * 0.08, ease: [0.22, 1, 0.36, 1] }}
                className="grid gap-3 py-7 sm:grid-cols-12 sm:gap-6"
              >
                <span className="font-mono text-xs font-semibold text-[#115E3F] dark:text-emerald-400 sm:col-span-2">
                  {item.number}
                </span>
                <div className="space-y-2 sm:col-span-10">
                  <h3 className="text-lg font-semibold tracking-tight text-[#141517] dark:text-foreground">
                    {item.title}
                  </h3>
                  <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                    {item.body}
                  </p>
                </div>
              </motion.div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
