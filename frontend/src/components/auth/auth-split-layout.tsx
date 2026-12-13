"use client";

import React from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Lock, Moon, ShieldCheck, Sun } from "lucide-react";
import { MotionConfig, motion } from "motion/react";

import { useTheme } from "@/components/providers/theme-provider";
import { Button } from "@/components/ui/button";

const GUARANTEES = [
  {
    title: "HttpOnly Session & CSRF Protection",
    detail: "Short-lived tokens with automatic rotation and server-side session revocation.",
  },
  {
    title: "Tenant-Isolated Workspaces",
    detail: "PostgreSQL Row-Level Security enforces strict isolation across every dataset.",
  },
  {
    title: "Evidence-Grounded Research Only",
    detail: "Deterministic financial calculations, Phase 8 QA gates, and zero autonomous trading.",
  },
];

export function AuthSplitLayout({
  eyebrow,
  headline,
  subheadline,
  children,
}: {
  eyebrow: string;
  headline: string;
  subheadline: string;
  children: React.ReactNode;
}): React.JSX.Element {
  const { theme, toggleTheme } = useTheme();

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-[#FAF9F6] text-[#141517] dark:bg-background dark:text-foreground lg:grid lg:grid-cols-12">
        {/* Editorial Left Panel */}
        <aside className="hidden flex-col justify-between border-r border-stone-200/90 bg-[#F4F3EF] p-10 dark:border-border dark:bg-card/60 lg:col-span-5 lg:flex xl:p-14">
          <div className="space-y-12">
            <div className="flex items-center justify-between">
              <Link href="/" className="flex items-center gap-2.5">
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-[#115E3F] font-mono text-xs font-bold tracking-tight text-white">
                  FP
                </span>
                <span className="text-base font-semibold tracking-tight text-[#141517] dark:text-foreground">
                  FinPilot
                </span>
              </Link>
              <Link
                href="/"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[#4B5058] transition-colors hover:text-[#141517] dark:text-muted-foreground dark:hover:text-foreground"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Back to overview
              </Link>
            </div>

            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
              className="space-y-4"
            >
              <p className="font-mono text-xs font-medium uppercase tracking-[0.16em] text-[#115E3F] dark:text-emerald-400">
                {eyebrow}
              </p>
              <h1 className="text-3xl font-semibold tracking-[-0.02em] text-[#141517] dark:text-foreground">
                {headline}
              </h1>
              <p className="text-sm leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                {subheadline}
              </p>
            </motion.div>

            <div className="divide-y divide-stone-300/80 border-t border-stone-300/80 dark:divide-border dark:border-border">
              {GUARANTEES.map((item, idx) => (
                <motion.div
                  key={item.title}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.4, delay: 0.1 + idx * 0.06 }}
                  className="flex items-start gap-3 py-4"
                >
                  <CheckCircle2
                    className="mt-0.5 h-4 w-4 shrink-0 text-[#115E3F] dark:text-emerald-400"
                    aria-hidden="true"
                  />
                  <div>
                    <p className="text-xs font-semibold text-[#141517] dark:text-foreground">
                      {item.title}
                    </p>
                    <p className="mt-0.5 text-xs leading-relaxed text-[#4B5058] dark:text-muted-foreground">
                      {item.detail}
                    </p>
                  </div>
                </motion.div>
              ))}
            </div>
          </div>

          <div className="flex items-center justify-between border-t border-stone-300/80 pt-5 text-[11px] text-[#4B5058] dark:border-border dark:text-muted-foreground">
            <span className="inline-flex items-center gap-1.5 font-mono">
              <Lock className="h-3.5 w-3.5 text-[#3B5978]" aria-hidden="true" />
              Workspace RBAC Enforced
            </span>
            <span className="inline-flex items-center gap-1 font-mono text-[#115E3F] dark:text-emerald-400">
              <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Decision-Support Only
            </span>
          </div>
        </aside>

        {/* Right Form Surface */}
        <div className="flex min-h-screen flex-col justify-between px-5 py-6 sm:px-10 lg:col-span-7">
          <div className="flex items-center justify-between">
            <Link href="/" className="flex items-center gap-2 lg:hidden">
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-[#115E3F] font-mono text-xs font-bold text-white">
                FP
              </span>
              <span className="text-sm font-semibold text-[#141517] dark:text-foreground">
                FinPilot
              </span>
            </Link>
            <div className="ml-auto flex items-center gap-2">
              <Link href="/" className="text-xs text-[#4B5058] hover:text-[#141517] lg:hidden">
                Home
              </Link>
              <Button
                variant="ghost"
                size="icon"
                onClick={toggleTheme}
                aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
              >
                {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
              </Button>
            </div>
          </div>

          <motion.main
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            className="mx-auto my-auto w-full max-w-md py-8"
          >
            {children}
          </motion.main>

          <p className="text-center font-mono text-[11px] text-[#4B5058] dark:text-muted-foreground">
            FinPilot Institutional Research Workbench · Research &amp; decision-support only.
          </p>
        </div>
      </div>
    </MotionConfig>
  );
}
