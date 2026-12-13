"use client";

import React from "react";
import Link from "next/link";
import {
  ArrowRight,
  Calculator,
  CheckCircle2,
  Database,
  FileText,
  Layers,
  Lock,
  Moon,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Sun,
} from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { FoundationStatus } from "@/components/foundation-status";
import { LandingHeroPreview } from "@/components/landing/landing-hero-preview";
import { ScrollReveal } from "@/components/landing/scroll-reveal";
import { useTheme } from "@/components/providers/theme-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const DATA_SOURCES_MARQUEE = [
  "SEC EDGAR · Tier 1 Primary",
  "FRED Macroeconomic · Tier 1 Primary",
  "World Bank Indicators · Tier 1 Primary",
  "IMF International Stats · Tier 1 Primary",
  "RBI Policy & Rates · Tier 1 Primary",
  "Alpha Vantage · Tier 2 Market Data",
  "PostgreSQL RLS · Tenant Isolated",
  "SHA-256 Exports · Auditable Delivery",
];

const CAPABILITIES = [
  {
    icon: Layers,
    accent: "text-blue-600",
    bg: "bg-blue-500/10",
    title: "Multi-Agent DAG Orchestration",
    description:
      "Deterministic planner coordinates Market, Financial Statement, Economic, Risk, Portfolio, and Investment Committee agents with dependency-aware scheduling.",
  },
  {
    icon: Database,
    accent: "text-indigo-600",
    bg: "bg-indigo-500/10",
    title: "Centralized MCP Gateway",
    description:
      "Read-only external tool governance with schema-drift detection, encrypted credential rotation, circuit breakers, and per-workspace rate limits.",
  },
  {
    icon: Calculator,
    accent: "text-emerald-600",
    bg: "bg-emerald-500/10",
    title: "Deterministic Financial Engine",
    description:
      "Exact Decimal arithmetic, canonical metric mapping, period/unit/sign isolation, and multi-source reconciliation — LLMs never fabricate math.",
  },
  {
    icon: ShieldCheck,
    accent: "text-amber-600",
    bg: "bg-amber-500/10",
    title: "Guardrails & Claim Verification",
    description:
      "Every material numerical and qualitative claim is checked against Phase 5 evidence and Phase 8 blocking QA gates before delivery.",
  },
  {
    icon: FileText,
    accent: "text-sky-600",
    bg: "bg-sky-500/10",
    title: "Auditable Report Delivery",
    description:
      "Assemble immutable 13-section research reports and export SHA-256 verified PDF, Markdown, and formula-safe CSV datasets.",
  },
  {
    icon: Lock,
    accent: "text-rose-600",
    bg: "bg-rose-500/10",
    title: "Tenant-Isolated Workspaces",
    description:
      "Server-enforced RBAC, PostgreSQL Row-Level Security across 162 policies, CSRF protection, and full audit logging.",
  },
];

const ARCHITECTURE_STEPS = [
  {
    step: "01",
    title: "Governed Ingestion",
    detail:
      "Approved MCP adapters retrieve SEC, FRED, and market payloads with raw hashing and source attribution.",
  },
  {
    step: "02",
    title: "Normalized Calculations",
    detail:
      "Statements, units, currencies, and ratios are normalized deterministically into validated financial records.",
  },
  {
    step: "03",
    title: "Parallel Agent DAG",
    detail:
      "Specialized agents analyze market, financials, macro, risk, and portfolio fit concurrently with bounded budgets.",
  },
  {
    step: "04",
    title: "QA & Export Delivery",
    detail:
      "Guardrails verify claims, Investment Committee synthesizes findings, and reports export with SHA-256 checksums.",
  },
];

export default function HomePage(): React.JSX.Element {
  const { user, activeWorkspace, loading } = useAuth();
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Floating Institutional Navbar */}
      <header className="sticky top-0 z-40 border-b bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link href={user ? "/overview" : "/"} className="flex items-center gap-2.5 font-semibold">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-xs font-bold text-primary-foreground shadow-sm">
              FP
            </span>
            <span className="text-base tracking-tight text-foreground">FinPilot</span>
            <Badge variant="outline" className="hidden font-mono text-[10px] sm:inline-flex">
              v0.2
            </Badge>
          </Link>

          <nav
            aria-label="Landing navigation"
            className="hidden items-center gap-6 text-sm md:flex"
          >
            <a
              href="#capabilities"
              className="text-muted-foreground transition-colors hover:text-foreground"
            >
              Capabilities
            </a>
            <a
              href="#architecture"
              className="text-muted-foreground transition-colors hover:text-foreground"
            >
              Architecture
            </a>
            <a
              href="#connectivity"
              className="text-muted-foreground transition-colors hover:text-foreground"
            >
              System Status
            </a>
          </nav>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              onClick={toggleTheme}
              aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>

            {loading ? null : user ? (
              <Link href="/overview">
                <Button size="sm" className="gap-1.5">
                  Open Workbench
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            ) : (
              <>
                <Link href="/login">
                  <Button variant="ghost" size="sm">
                    Sign In
                  </Button>
                </Link>
                <Link href="/register">
                  <Button size="sm">Get Started</Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b">
        <div
          aria-hidden="true"
          className="bg-finpilot-grid pointer-events-none absolute inset-0 opacity-45"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 left-1/2 h-96 w-[44rem] -translate-x-1/2 rounded-full bg-primary/15 blur-3xl"
        />

        <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:py-24">
          <div className="space-y-6 lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border bg-card/90 px-3 py-1 text-xs font-medium text-foreground shadow-sm">
              <span className="inline-flex h-2 w-2 animate-ping rounded-full bg-emerald-500" />
              <Sparkles className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>Institutional Multi-Agent Research Platform</span>
            </div>

            <h1 className="text-4xl font-bold tracking-tight text-foreground sm:text-5xl lg:leading-[1.1]">
              Evidence-Grounded{" "}
              <span className="bg-gradient-to-r from-primary via-blue-500 to-emerald-600 bg-clip-text text-transparent">
                Financial Intelligence
              </span>
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
              Coordinate six specialized financial research agents across governed MCP data feeds,
              deterministic calculations, and blocking QA gates — delivering auditable reports with
              zero fabricated numbers.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              {loading ? null : user ? (
                <>
                  <Link href="/overview">
                    <Button size="lg" className="gap-2 shadow-md">
                      Open Research Overview
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </Link>
                  <Link href="/research/new">
                    <Button size="lg" variant="outline">
                      Start New Research
                    </Button>
                  </Link>
                  {activeWorkspace ? (
                    <span className="w-full text-xs text-muted-foreground sm:w-auto">
                      Active workspace: <strong>{activeWorkspace.name}</strong>
                    </span>
                  ) : null}
                </>
              ) : (
                <>
                  <Link href="/login">
                    <Button size="lg" className="gap-2 shadow-md">
                      Sign In to Workspace
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </Link>
                  <Link href="/register">
                    <Button size="lg" variant="outline">
                      Create Analyst Account
                    </Button>
                  </Link>
                </>
              )}
            </div>

            <div className="grid grid-cols-2 gap-4 border-t pt-6 sm:grid-cols-4">
              <div>
                <p className="font-mono text-2xl font-bold tabular-nums text-foreground">6</p>
                <p className="text-xs text-muted-foreground">Specialized Agents</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-bold tabular-nums text-foreground">13</p>
                <p className="text-xs text-muted-foreground">Report Sections</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-bold tabular-nums text-emerald-600">100%</p>
                <p className="text-xs text-muted-foreground">Evidence Linked</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-bold tabular-nums text-foreground">RLS</p>
                <p className="text-xs text-muted-foreground">Tenant Isolated</p>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            <LandingHeroPreview />
          </div>
        </div>
      </section>

      {/* Infinite Data Provider Marquee */}
      <div className="overflow-hidden border-b bg-muted/35 py-3">
        <div className="animate-finpilot-marquee flex items-center gap-8">
          {[...DATA_SOURCES_MARQUEE, ...DATA_SOURCES_MARQUEE].map((item, idx) => (
            <div
              key={`${item}-${idx}`}
              className="flex shrink-0 items-center gap-2 font-mono text-xs text-muted-foreground"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
              <span>{item}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Capabilities Bento Grid */}
      <section id="capabilities" className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <ScrollReveal>
          <div className="max-w-2xl space-y-2">
            <p className="font-mono text-xs font-semibold uppercase tracking-wider text-primary">
              Platform Architecture
            </p>
            <h2 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
              Built for Institutional Rigor &amp; Auditability
            </h2>
            <p className="text-sm text-muted-foreground">
              Every workflow separates deterministic financial arithmetic from LLM synthesis and
              enforces workspace isolation server-side.
            </p>
          </div>
        </ScrollReveal>

        <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {CAPABILITIES.map((cap, idx) => {
            const Icon = cap.icon;
            return (
              <ScrollReveal key={cap.title} delayMs={idx * 70}>
                <Card className="h-full transition-all duration-300 hover:-translate-y-1 hover:border-primary/40 hover:shadow-md">
                  <CardHeader>
                    <div
                      className={`mb-2 inline-flex h-10 w-10 items-center justify-center rounded-lg ${cap.bg}`}
                    >
                      <Icon className={`h-5 w-5 ${cap.accent}`} aria-hidden="true" />
                    </div>
                    <CardTitle className="text-base">{cap.title}</CardTitle>
                    <CardDescription className="text-xs leading-relaxed">
                      {cap.description}
                    </CardDescription>
                  </CardHeader>
                </Card>
              </ScrollReveal>
            );
          })}
        </div>
      </section>

      {/* 4-Stage Pipeline Flow */}
      <section id="architecture" className="border-y bg-muted/25 py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <ScrollReveal>
            <div className="max-w-2xl space-y-2">
              <p className="font-mono text-xs font-semibold uppercase tracking-wider text-primary">
                End-to-End Lifecycle
              </p>
              <h2 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
                From Raw Filings to Verified Research Memo
              </h2>
            </div>
          </ScrollReveal>

          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {ARCHITECTURE_STEPS.map((item, idx) => (
              <ScrollReveal key={item.step} delayMs={idx * 90}>
                <div className="relative h-full rounded-xl border bg-card p-5 shadow-sm transition-colors hover:border-primary/40">
                  <span className="font-mono text-xs font-bold text-primary">STEP {item.step}</span>
                  <h3 className="mt-2 text-sm font-semibold text-foreground">{item.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                    {item.detail}
                  </p>
                </div>
              </ScrollReveal>
            ))}
          </div>
        </div>
      </section>

      {/* Compliance Notice & Live System Status */}
      <section id="connectivity" className="mx-auto max-w-7xl space-y-8 px-4 py-14 sm:px-6">
        <ScrollReveal>
          <Card className="border-amber-300/70 bg-amber-50/60 dark:border-amber-900 dark:bg-amber-950/30">
            <CardContent className="flex items-start gap-3 p-4 text-xs text-amber-950 dark:text-amber-100">
              <ShieldAlert
                className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-400"
                aria-hidden="true"
              />
              <p>
                <strong>Decision-Support Boundary:</strong> FinPilot outputs structured analytical
                research and QA diagnostics only. It never issues personalized investment advice,
                brokerage orders, or autonomous portfolio execution.
              </p>
            </CardContent>
          </Card>
        </ScrollReveal>

        <ScrollReveal delayMs={80}>
          <FoundationStatus />
        </ScrollReveal>
      </section>

      <footer className="border-t bg-card py-6 text-xs text-muted-foreground">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 sm:px-6">
          <div className="flex items-center gap-2 font-medium text-foreground">
            <span className="inline-flex h-5 w-5 items-center justify-center rounded bg-primary text-[10px] font-bold text-primary-foreground">
              FP
            </span>
            <span>FinPilot Institutional Research Workbench</span>
          </div>
          <span>Research &amp; decision-support only — not investment advice.</span>
        </div>
      </footer>
    </div>
  );
}
