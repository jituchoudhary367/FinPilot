"use client";

import React, { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, ArrowRight, CheckCircle2, Layers } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { listCompanies, listEvidence, listPortfolios } from "@/services/data";
import { createResearchRun, listAgents } from "@/services/research";
import type { Company, EvidenceRecord, Portfolio } from "@/types/data";
import type { AgentRegistration, ResearchCategory } from "@/types/research";

const RESEARCH_TYPES: Array<{
  value: ResearchCategory;
  label: string;
  description: string;
  expectedAgents: string[];
}> = [
  {
    value: "company_research",
    label: "Company Research",
    description: "Deep-dive on business model, competitive positioning, and financials.",
    expectedAgents: [
      "market_research",
      "financial_statement",
      "risk_analysis",
      "investment_committee",
    ],
  },
  {
    value: "financial_performance",
    label: "Financial Performance Analysis",
    description: "Income statement, balance sheet, cash flows, and deterministic Phase 5 ratios.",
    expectedAgents: ["financial_statement", "risk_analysis", "investment_committee"],
  },
  {
    value: "risk_analysis",
    label: "Risk Analysis",
    description:
      "Multi-pillar risk register across financial, operational, regulatory, & macro risks.",
    expectedAgents: [
      "financial_statement",
      "economic_research",
      "risk_analysis",
      "investment_committee",
    ],
  },
  {
    value: "portfolio_analysis",
    label: "Portfolio Analysis",
    description:
      "Holdings concentration, currency/sector exposures, & scenario stress diagnostics.",
    expectedAgents: [
      "portfolio_analysis",
      "risk_analysis",
      "economic_research",
      "investment_committee",
    ],
  },
  {
    value: "macroeconomic_research",
    label: "Macroeconomic Research",
    description: "Inflation, rates, GDP trends, monetary/fiscal stance, and industry impact.",
    expectedAgents: ["economic_research", "market_research", "investment_committee"],
  },
  {
    value: "comprehensive_investment_research",
    label: "Comprehensive Investment Research",
    description:
      "Full multi-agent synthesis across Market, Financials, Macro, Risk, Portfolio, & IC.",
    expectedAgents: [
      "market_research",
      "financial_statement",
      "economic_research",
      "risk_analysis",
      "portfolio_analysis",
      "investment_committee",
    ],
  },
];

function ResearchWizardContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();

  const [step, setStep] = useState(1);
  const [title, setTitle] = useState("");
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<ResearchCategory>("comprehensive_investment_research");

  const [companyId, setCompanyId] = useState("");
  const [portfolioId, setPortfolioId] = useState("");
  const [tickersInput, setTickersInput] = useState("");
  const [geography, setGeography] = useState("US");
  const [reportingPeriod, setReportingPeriod] = useState("FY2025");
  const [currency, setCurrency] = useState("USD");
  const [timeHorizon, setTimeHorizon] = useState("medium_term");
  const [instructions, setInstructions] = useState("");
  const [selectedEvidenceIds, setSelectedEvidenceIds] = useState<string[]>([]);

  const [companies, setCompanies] = useState<Company[]>([]);
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [evidenceList, setEvidenceList] = useState<EvidenceRecord[]>([]);
  const [agents, setAgents] = useState<AgentRegistration[]>([]);

  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const prePortfolio = searchParams.get("portfolioId");
    const preCategory = searchParams.get("category") as ResearchCategory | null;
    if (prePortfolio) setPortfolioId(prePortfolio);
    if (preCategory && RESEARCH_TYPES.some((t) => t.value === preCategory)) {
      setCategory(preCategory);
    }
  }, [searchParams]);

  useEffect(() => {
    if (!activeWorkspace) return;
    let cancelled = false;
    Promise.all([
      listCompanies(activeWorkspace.id).catch(() => ({ items: [] })),
      listPortfolios(activeWorkspace.id).catch(() => ({ items: [] })),
      listEvidence(activeWorkspace.id).catch(() => ({ items: [] })),
      listAgents(activeWorkspace.id).catch(() => ({ items: [] })),
    ]).then(([c, p, e, a]) => {
      if (cancelled) return;
      setCompanies(c.items);
      setPortfolios(p.items);
      setEvidenceList(e.items);
      setAgents(a.items);
    });
    return () => {
      cancelled = true;
    };
  }, [activeWorkspace]);

  const activeTypeConfig = RESEARCH_TYPES.find((t) => t.value === category) ?? RESEARCH_TYPES[5]!;

  function toggleEvidence(id: string): void {
    setSelectedEvidenceIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  }

  function handleNext(): void {
    setValidationError(null);
    if (step === 1) {
      if (query.trim().length < 3) {
        setValidationError("Research objective must be at least 3 characters.");
        return;
      }
      if (title.trim() && title.trim().length < 2) {
        setValidationError("Title must be at least 2 characters when provided.");
        return;
      }
    }
    if (step === 2) {
      if (category === "portfolio_analysis" && !portfolioId) {
        setValidationError("Please select a workspace portfolio for Portfolio Analysis workflows.");
        return;
      }
    }
    setStep((s) => Math.min(4, s + 1));
  }

  async function handleSubmit(): Promise<void> {
    if (!activeWorkspace || submitting) return;
    setSubmitting(true);
    setSubmitError(null);
    try {
      const tickers = tickersInput
        .split(",")
        .map((t) => t.trim().toUpperCase())
        .filter(Boolean);

      const response = await createResearchRun(activeWorkspace.id, {
        title: title.trim() || undefined,
        query: query.trim(),
        research_category: category,
        target_company_id: companyId || null,
        target_portfolio_id: portfolioId || null,
        tickers,
        evidence_ids: selectedEvidenceIds,
        parameters: {
          geography: geography.trim() || undefined,
          reporting_period: reportingPeriod.trim() || undefined,
          currency: currency.trim().toUpperCase() || undefined,
          time_horizon: timeHorizon,
          analyst_instructions: instructions.trim() || undefined,
        },
        execute_immediately: true,
      });
      router.push(`/research/${response.run.id}`);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Failed to submit research workflow");
      setSubmitting(false);
    }
  }

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
          <CardDescription>Select a workspace before creating a research workflow.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Create Research Workflow
          </h1>
          <p className="text-sm text-muted-foreground">
            Configure objective, validated workspace scope, agent DAG expectations, & submit.
          </p>
        </div>
        <Link href="/research">
          <Button variant="ghost" size="sm">
            Cancel
          </Button>
        </Link>
      </div>

      {/* Stepper Header */}
      <ol className="grid grid-cols-2 gap-2 sm:grid-cols-4" aria-label="Wizard steps">
        {[
          { num: 1, name: "Objective & Type" },
          { num: 2, name: "Scope & Inputs" },
          { num: 3, name: "Agents & Plan" },
          { num: 4, name: "Review & Submit" },
        ].map((item) => (
          <li
            key={item.num}
            className={`rounded-lg border px-3 py-2 text-xs font-medium ${
              step === item.num
                ? "border-slate-900 bg-slate-900 text-white"
                : step > item.num
                  ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                  : "bg-white text-muted-foreground"
            }`}
          >
            Step {item.num}: {item.name}
          </li>
        ))}
      </ol>

      {validationError ? (
        <div
          className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"
          role="alert"
        >
          {validationError}
        </div>
      ) : null}

      {submitError ? (
        <div
          className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900"
          role="alert"
        >
          {submitError}
        </div>
      ) : null}

      {step === 1 ? (
        <Card>
          <CardHeader>
            <CardTitle>Step 1 — Research Objective & Type</CardTitle>
            <CardDescription>
              Define the research question and select one of FinPilot&apos;s supported multi-agent
              workflow categories.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="research-title">Workflow Title (optional)</Label>
              <Input
                id="research-title"
                placeholder="e.g. Acme Technologies FY2025 Investment Memo"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="research-query">Research Objective / Question *</Label>
              <textarea
                id="research-query"
                rows={3}
                className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                placeholder="Evaluate FY2025 revenue quality, cash conversion, competitive moat, & risk exposures..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </div>

            <div className="space-y-2">
              <Label>Research Workflow Category *</Label>
              <div className="grid gap-3 sm:grid-cols-2">
                {RESEARCH_TYPES.map((rt) => (
                  <button
                    key={rt.value}
                    type="button"
                    onClick={() => setCategory(rt.value)}
                    className={`rounded-lg border p-3 text-left transition-colors ${
                      category === rt.value
                        ? "border-slate-900 bg-slate-900/5 ring-1 ring-slate-900"
                        : "bg-white hover:bg-slate-50"
                    }`}
                  >
                    <p className="text-sm font-semibold text-slate-900">{rt.label}</p>
                    <p className="mt-1 text-xs text-muted-foreground">{rt.description}</p>
                  </button>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {step === 2 ? (
        <Card>
          <CardHeader>
            <CardTitle>Step 2 — Supported Scope & Workspace Entities</CardTitle>
            <CardDescription>
              Bind this workflow to verified workspace companies, portfolios, tickers, & evidence.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="scope-company">Target Company (workspace registry)</Label>
                <select
                  id="scope-company"
                  className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={companyId}
                  onChange={(e) => setCompanyId(e.target.value)}
                >
                  <option value="">None / Multi-company</option>
                  {companies.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.country} · {c.currency})
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="scope-portfolio">
                  Target Portfolio {category === "portfolio_analysis" ? "*" : "(optional)"}
                </Label>
                <select
                  id="scope-portfolio"
                  className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={portfolioId}
                  onChange={(e) => setPortfolioId(e.target.value)}
                >
                  <option value="">None (Portfolio agent skipped when omitted)</option>
                  {portfolios.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.base_currency})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-4">
              <div className="space-y-1.5 sm:col-span-2">
                <Label htmlFor="scope-tickers">Tickers (comma-separated)</Label>
                <Input
                  id="scope-tickers"
                  placeholder="ACME, MSFT"
                  value={tickersInput}
                  onChange={(e) => setTickersInput(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="scope-period">Reporting Period</Label>
                <Input
                  id="scope-period"
                  value={reportingPeriod}
                  onChange={(e) => setReportingPeriod(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="scope-currency">Currency</Label>
                <Input
                  id="scope-currency"
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="scope-geo">Region / Geography</Label>
                <Input
                  id="scope-geo"
                  value={geography}
                  onChange={(e) => setGeography(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="scope-horizon">Analytical Time Horizon</Label>
                <select
                  id="scope-horizon"
                  className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={timeHorizon}
                  onChange={(e) => setTimeHorizon(e.target.value)}
                >
                  <option value="short_term">Short Term (&lt; 1 Year)</option>
                  <option value="medium_term">Medium Term (1–3 Years)</option>
                  <option value="long_term">Long Term (3+ Years)</option>
                </select>
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="scope-instructions">Focus Instructions (optional)</Label>
              <Input
                id="scope-instructions"
                placeholder="Highlight operating cash conversion & debt covenant headroom"
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
              />
            </div>

            {evidenceList.length > 0 ? (
              <div className="space-y-2">
                <Label>
                  Attach Validated Workspace Evidence ({selectedEvidenceIds.length} selected)
                </Label>
                <div className="max-h-40 space-y-1.5 overflow-y-auto rounded-md border p-2.5">
                  {evidenceList.map((ev) => (
                    <label key={ev.id} className="flex items-center gap-2 text-xs">
                      <input
                        type="checkbox"
                        checked={selectedEvidenceIds.includes(ev.id)}
                        onChange={() => toggleEvidence(ev.id)}
                      />
                      <span className="font-medium">{ev.title ?? ev.evidence_type}</span>
                      <Badge variant="outline" className="text-[10px]">
                        {ev.validation_status}
                      </Badge>
                    </label>
                  ))}
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>
      ) : null}

      {step === 3 ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Layers className="h-5 w-5 text-slate-700" aria-hidden="true" />
              Step 3 — Agent Orchestration Plan & Guardrails
            </CardTitle>
            <CardDescription>
              The backend planner deterministically builds the DAG, respects execution budgets, and
              automatically runs Phase 8 Research QA upon completion.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              {activeTypeConfig.expectedAgents.map((agentKey) => {
                const reg = agents.find((a) => a.agent_type === agentKey);
                const isSkippedPortfolio = agentKey === "portfolio_analysis" && !portfolioId;
                return (
                  <div
                    key={agentKey}
                    className={`rounded-lg border p-3 ${
                      isSkippedPortfolio ? "border-dashed bg-slate-50 opacity-75" : "bg-white"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-semibold text-slate-900">
                        {reg?.name ?? agentKey.replaceAll("_", " ")}
                      </p>
                      <Badge variant={isSkippedPortfolio ? "outline" : "default"}>
                        {isSkippedPortfolio ? "Auto-Skipped" : `v${reg?.version ?? "1.0.0"}`}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {isSkippedPortfolio
                        ? "Portfolio Analysis Agent is intentionally skipped because no target portfolio was bound."
                        : (reg?.description ?? "Specialized FinPilot domain research agent.")}
                    </p>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {step === 4 ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-emerald-700" aria-hidden="true" />
              Step 4 — Review & Launch Research Workflow
            </CardTitle>
            <CardDescription>
              Confirm your workspace-scoped research parameters before execution.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="grid gap-2 rounded-lg border bg-slate-50 p-4 sm:grid-cols-2">
              <div>
                <p className="text-xs text-muted-foreground">Workspace</p>
                <p className="font-medium">{activeWorkspace.name}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Workflow Type</p>
                <p className="font-medium">{activeTypeConfig.label}</p>
              </div>
              <div className="sm:col-span-2">
                <p className="text-xs text-muted-foreground">Objective</p>
                <p className="font-medium">{query}</p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Company</p>
                <p className="font-medium">
                  {companies.find((c) => c.id === companyId)?.name ?? "None"}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Portfolio</p>
                <p className="font-medium">
                  {portfolios.find((p) => p.id === portfolioId)?.name ?? "None"}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Scope</p>
                <p className="font-medium">
                  {reportingPeriod} · {currency} · {geography}
                </p>
              </div>
              <div>
                <p className="text-xs text-muted-foreground">Attached Evidence</p>
                <p className="font-medium">{selectedEvidenceIds.length} records</p>
              </div>
            </div>
          </CardContent>
        </Card>
      ) : null}

      <div className="flex items-center justify-between">
        <Button
          variant="outline"
          disabled={step === 1 || submitting}
          onClick={() => setStep((s) => Math.max(1, s - 1))}
          className="gap-1.5"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back
        </Button>

        {step < 4 ? (
          <Button onClick={handleNext} className="gap-1.5">
            Continue
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        ) : (
          <Button onClick={() => void handleSubmit()} disabled={submitting} className="gap-1.5">
            {submitting ? "Launching Multi-Agent Workflow..." : "Launch Research Workflow"}
          </Button>
        )}
      </div>
    </div>
  );
}

export default function NewResearchPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <ResearchWizardContent />
      </RequireAuth>
    </AppShell>
  );
}
