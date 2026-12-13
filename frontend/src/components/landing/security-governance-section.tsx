"use client";

import React from "react";
import { motion } from "motion/react";

const SECURITY_CONTROLS = [
  {
    title: "Workspace Isolation",
    spec: "162 PostgreSQL RLS Policies",
    detail:
      "Tenant boundaries are enforced directly at the database session layer across research runs, financial observations, evidence records, QA evaluations, and report exports.",
  },
  {
    title: "Role-Based Access Control",
    spec: "Owner · Admin · Member · Viewer",
    detail:
      "Backend dependencies verify workspace membership and fine-grained permissions on every request; Viewer roles cannot trigger tool approvals, exports, or workflow mutations.",
  },
  {
    title: "Controlled Tool Execution",
    spec: "Centralized MCP Gateway",
    detail:
      "External tools are restricted to approved read-only endpoints, gated by schema-drift fingerprints, per-workspace rate limits, SSRF/command guards, and bounded timeouts.",
  },
  {
    title: "Research Auditability",
    spec: "Immutable Versions & SHA-256",
    detail:
      "Every report version preserves agent versions, evidence IDs, calculation references, and SHA-256 export checksums alongside structured workspace audit logs.",
  },
  {
    title: "Data & Credential Governance",
    spec: "Encrypted at Rest · Zero Log Leakage",
    detail:
      "Provider credentials are stored encrypted outside ordinary application tables, never returned in API payloads, and automatically scrubbed from structured JSON logs.",
  },
  {
    title: "Operational Reliability",
    spec: "Health Probes & Encrypted DR",
    detail:
      "Includes /health/live, /health/ready, and /health/dependencies endpoints, workspace 24-hour LLM token budgets, and SHA-256 verified encrypted PostgreSQL backup scripts.",
  },
];

export function SecurityGovernanceSection(): React.JSX.Element {
  return (
    <section
      id="security"
      className="border-t border-stone-200/80 bg-[#F4F3EF] py-20 dark:border-border dark:bg-muted/20 sm:py-28"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-8">
        <div className="max-w-2xl space-y-3">
          <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
            Security &amp; Governance
          </p>
          <h2 className="text-3xl font-semibold tracking-tight text-[#141517] dark:text-foreground sm:text-4xl">
            Engineered with defense-in-depth from query to export.
          </h2>
          <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground sm:text-base">
            Every control listed below reflects implemented and tested server-side enforcement
            across the FinPilot platform.
          </p>
        </div>

        <div className="mt-12 grid gap-x-10 gap-y-8 md:grid-cols-2 lg:grid-cols-3">
          {SECURITY_CONTROLS.map((ctrl, idx) => (
            <motion.div
              key={ctrl.title}
              initial={{ opacity: 0, y: 14 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.2 }}
              transition={{ duration: 0.4, delay: idx * 0.05 }}
              className="border-t border-stone-300/80 pt-5 dark:border-border"
            >
              <p className="font-mono text-[11px] font-medium text-[#3B5978] dark:text-sky-400">
                {ctrl.spec}
              </p>
              <h3 className="mt-1.5 text-base font-semibold text-[#141517] dark:text-foreground">
                {ctrl.title}
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                {ctrl.detail}
              </p>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}
