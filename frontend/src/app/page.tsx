"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, FileText, Layers, ShieldAlert } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { FoundationStatus } from "@/components/foundation-status";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function HomePage(): React.JSX.Element {
  const { user, activeWorkspace, loading } = useAuth();

  return (
    <AppShell>
      <div className="space-y-8">
        <section className="rounded-2xl border bg-white p-8 shadow-sm">
          <div className="max-w-3xl space-y-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
              FinPilot Institutional Research Workbench
            </p>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
              Evidence-Grounded Multi-Agent Financial Research
            </h1>
            <p className="text-base text-slate-600">
              Run specialized financial research workflows, monitor real-time agent orchestration,
              inspect claim verification & QA quality gates, and export auditable reports across
              workspace-isolated teams.
            </p>
            <div className="flex flex-wrap items-center gap-3 pt-2">
              {loading ? null : user ? (
                <>
                  <Link href="/overview">
                    <Button className="gap-2">
                      Open Research Overview
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </Link>
                  <Link href="/research/new">
                    <Button variant="outline">Start New Research</Button>
                  </Link>
                  {activeWorkspace ? (
                    <span className="text-xs text-muted-foreground">
                      Active workspace: <strong>{activeWorkspace.name}</strong>
                    </span>
                  ) : null}
                </>
              ) : (
                <>
                  <Link href="/login">
                    <Button className="gap-2">
                      Sign In to Workspace
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </Link>
                  <Link href="/register">
                    <Button variant="outline">Create Analyst Account</Button>
                  </Link>
                </>
              )}
            </div>
          </div>
        </section>

        <section className="grid gap-4 md:grid-cols-3">
          <Card>
            <CardHeader>
              <Layers className="h-5 w-5 text-blue-700" aria-hidden="true" />
              <CardTitle className="text-base">Multi-Agent DAG Execution</CardTitle>
              <CardDescription>
                Coordinate Market, Financial Statement, Risk, Portfolio, Macroeconomic, and
                Investment Committee agents.
              </CardDescription>
            </CardHeader>
          </Card>

          <Card>
            <CardHeader>
              <CheckCircle2 className="h-5 w-5 text-emerald-700" aria-hidden="true" />
              <CardTitle className="text-base">Claim Verification & QA Gates</CardTitle>
              <CardDescription>
                Every numerical figure and qualitative finding links to workspace evidence and Phase
                8 blocking QA gates.
              </CardDescription>
            </CardHeader>
          </Card>

          <Card>
            <CardHeader>
              <FileText className="h-5 w-5 text-slate-800" aria-hidden="true" />
              <CardTitle className="text-base">Auditable Report Delivery</CardTitle>
              <CardDescription>
                Export versioned PDF, Markdown, and formula-safe CSV artifacts or share cleanly
                within workspace boundaries.
              </CardDescription>
            </CardHeader>
          </Card>
        </section>

        <Card className="border-amber-200 bg-amber-50/50">
          <CardContent className="flex items-start gap-3 p-4 text-xs text-amber-950">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <p>
              <strong>Decision-Support Boundary:</strong> FinPilot outputs structured analytical
              research and QA diagnostics only. It never issues personalized investment advice,
              brokerage orders, or autonomous portfolio execution.
            </p>
          </CardContent>
        </Card>

        <FoundationStatus />
      </div>
    </AppShell>
  );
}
