"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowRight, ChevronDown, ChevronUp, ShieldAlert } from "lucide-react";
import { motion } from "motion/react";

import { useAuth } from "@/components/auth/auth-provider";
import { FoundationStatus } from "@/components/foundation-status";
import { Button } from "@/components/ui/button";

export function FinalCtaAndFooter(): React.JSX.Element {
  const { user, loading } = useAuth();
  const [showConnectivity, setShowConnectivity] = useState(false);

  return (
    <>
      {/* Final CTA */}
      <section className="bg-[#FAF9F6] py-20 dark:bg-background sm:py-28">
        <div className="mx-auto max-w-5xl px-5 sm:px-8">
          <motion.div
            initial={{ opacity: 0, y: 18 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, amount: 0.25 }}
            transition={{ duration: 0.5 }}
            className="rounded-2xl border border-stone-200/90 bg-white px-6 py-14 text-center shadow-sm dark:border-border dark:bg-card sm:px-12"
          >
            <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
              FinPilot Workbench
            </p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight text-[#141517] dark:text-foreground sm:text-4xl">
              See the bigger financial picture.
            </h2>
            <p className="mx-auto mt-4 max-w-xl text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground sm:text-base">
              Bring financial data, research workflows and analytical perspectives into one
              intelligence platform.
            </p>
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              {loading ? null : (
                <Link href={user ? "/overview" : "/register"}>
                  <Button
                    size="lg"
                    className="gap-2 rounded-lg bg-[#115E3F] px-7 text-white hover:bg-[#0D4A31]"
                  >
                    Explore FinPilot
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                </Link>
              )}
              <Link href={user ? "/research/new" : "/login"}>
                <Button
                  size="lg"
                  variant="outline"
                  className="rounded-lg border-stone-300 text-[#141517] hover:bg-stone-100 dark:border-border dark:text-foreground"
                >
                  {user ? "Start New Research" : "Sign In"}
                </Button>
              </Link>
            </div>

            <div className="mx-auto mt-8 flex max-w-2xl items-start gap-2.5 rounded-lg border border-amber-200/80 bg-amber-50/50 px-4 py-3 text-left text-xs text-amber-950 dark:border-amber-900 dark:bg-amber-950/20 dark:text-amber-100">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
              <p>
                <strong>Decision-Support Boundary:</strong> FinPilot produces structured analytical
                research and QA diagnostics only. It never issues personalized investment advice or
                executes trades.
              </p>
            </div>
          </motion.div>

          {/* Collapsible Live System Connectivity Probe */}
          <div className="mt-8">
            <button
              type="button"
              onClick={() => setShowConnectivity((prev) => !prev)}
              className="mx-auto flex items-center gap-1.5 font-mono text-xs text-[#4B5058] transition-colors hover:text-[#141517] dark:text-muted-foreground dark:hover:text-foreground"
            >
              <span>{showConnectivity ? "Hide" : "Inspect"} Live Backend Connectivity</span>
              {showConnectivity ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </button>
            {showConnectivity ? (
              <div className="mt-6 rounded-xl border border-stone-200/90 bg-white p-6 dark:border-border dark:bg-card">
                <FoundationStatus />
              </div>
            ) : null}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-stone-200/90 bg-[#F4F3EF] py-14 text-xs text-[#4B5058] dark:border-border dark:bg-card dark:text-muted-foreground">
        <div className="mx-auto grid max-w-7xl gap-10 px-5 sm:grid-cols-2 sm:px-8 lg:grid-cols-5">
          <div className="space-y-3 lg:col-span-2">
            <div className="flex items-center gap-2.5">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-[#115E3F] font-mono text-xs font-bold text-white">
                FP
              </span>
              <span className="text-sm font-semibold text-[#141517] dark:text-foreground">
                FinPilot
              </span>
            </div>
            <p className="max-w-xs leading-relaxed">
              Multi-agent financial intelligence and decision-support platform engineered for
              evidence-grounded research, deterministic math, and workspace auditability.
            </p>
          </div>

          <div className="space-y-2.5">
            <p className="font-semibold text-[#141517] dark:text-foreground">Product</p>
            <ul className="space-y-1.5">
              <li>
                <Link href="/overview" className="hover:text-[#141517] dark:hover:text-foreground">
                  Executive Overview
                </Link>
              </li>
              <li>
                <Link href="/research" className="hover:text-[#141517] dark:hover:text-foreground">
                  Research Workspace
                </Link>
              </li>
              <li>
                <Link href="/reports" className="hover:text-[#141517] dark:hover:text-foreground">
                  Research Reports
                </Link>
              </li>
              <li>
                <Link
                  href="/portfolios"
                  className="hover:text-[#141517] dark:hover:text-foreground"
                >
                  Portfolio Intelligence
                </Link>
              </li>
            </ul>
          </div>

          <div className="space-y-2.5">
            <p className="font-semibold text-[#141517] dark:text-foreground">Capabilities</p>
            <ul className="space-y-1.5">
              <li>
                <a href="#capabilities" className="hover:text-[#141517] dark:hover:text-foreground">
                  Financial Analysis
                </a>
              </li>
              <li>
                <a href="#workflow" className="hover:text-[#141517] dark:hover:text-foreground">
                  6-Stage Workflow
                </a>
              </li>
              <li>
                <Link
                  href="/financials"
                  className="hover:text-[#141517] dark:hover:text-foreground"
                >
                  Financial Explorer
                </Link>
              </li>
              <li>
                <Link
                  href="/data-sources"
                  className="hover:text-[#141517] dark:hover:text-foreground"
                >
                  MCP Gateway &amp; Sources
                </Link>
              </li>
            </ul>
          </div>

          <div className="space-y-2.5">
            <p className="font-semibold text-[#141517] dark:text-foreground">
              Security &amp; Access
            </p>
            <ul className="space-y-1.5">
              <li>
                <a href="#security" className="hover:text-[#141517] dark:hover:text-foreground">
                  Security &amp; RLS
                </a>
              </li>
              <li>
                <Link href="/qa" className="hover:text-[#141517] dark:hover:text-foreground">
                  QA &amp; Evaluation
                </Link>
              </li>
              <li>
                <Link
                  href="/operations"
                  className="hover:text-[#141517] dark:hover:text-foreground"
                >
                  Operations &amp; Quotas
                </Link>
              </li>
              <li>
                <Link href="/login" className="hover:text-[#141517] dark:hover:text-foreground">
                  Sign In / Register
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mx-auto mt-10 flex max-w-7xl flex-wrap items-center justify-between gap-3 border-t border-stone-300/70 px-5 pt-6 dark:border-border sm:px-8">
          <span>FinPilot — Multi-Agent Financial Intelligence</span>
          <span>Analytical research &amp; decision-support only. Not investment advice.</span>
        </div>
      </footer>
    </>
  );
}
