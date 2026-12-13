"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { FolderKanban, Play } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { listPortfolioHoldings, listPortfolios, listSecurities } from "@/services/data";
import type { Portfolio, PortfolioHolding, Security } from "@/types/data";

function PortfoliosContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [securities, setSecurities] = useState<Security[]>([]);
  const [holdingsByPortfolio, setHoldingsByPortfolio] = useState<
    Record<string, PortfolioHolding[]>
  >({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeWorkspace) return;
    let cancelled = false;
    setLoading(true);
    Promise.all([
      listPortfolios(activeWorkspace.id),
      listSecurities(activeWorkspace.id).catch(() => ({ items: [] })),
    ])
      .then(async ([pRes, sRes]) => {
        if (cancelled) return;
        setPortfolios(pRes.items);
        setSecurities(sRes.items);
        const holdingsMap: Record<string, PortfolioHolding[]> = {};
        await Promise.all(
          pRes.items.map(async (p) => {
            const h = await listPortfolioHoldings(activeWorkspace.id, p.id).catch(() => ({
              items: [],
            }));
            holdingsMap[p.id] = h.items;
          })
        );
        if (!cancelled) setHoldingsByPortfolio(holdingsMap);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load portfolios");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeWorkspace]);

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
          <CardDescription>Select a workspace to explore portfolios.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">Portfolios</h1>
          <p className="text-sm text-muted-foreground">
            Inspect holdings, security exposure, and launch Portfolio Analysis workflows.
          </p>
        </div>
        <Link href="/research/new?category=portfolio_analysis">
          <Button className="gap-1.5">
            <Play className="h-4 w-4" aria-hidden="true" />
            Launch Portfolio Research
          </Button>
        </Link>
      </div>

      {error ? (
        <div
          className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
          role="alert"
        >
          {error}
        </div>
      ) : null}

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading portfolios...</p>
      ) : portfolios.length === 0 ? (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            No portfolios registered in this workspace yet.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {portfolios.map((p) => {
            const holdings = holdingsByPortfolio[p.id] ?? [];
            return (
              <Card key={p.id}>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <FolderKanban className="h-4 w-4 text-primary" aria-hidden="true" />
                      {p.name}
                    </CardTitle>
                    <CardDescription>
                      {p.description ?? "Workspace research portfolio"}
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">{p.base_currency}</Badge>
                    <Link href={`/research/new?portfolioId=${p.id}&category=portfolio_analysis`}>
                      <Button size="sm" variant="outline">
                        Analyze Portfolio
                      </Button>
                    </Link>
                  </div>
                </CardHeader>
                <CardContent>
                  {holdings.length === 0 ? (
                    <p className="text-xs text-muted-foreground">No positions recorded yet.</p>
                  ) : (
                    <div className="overflow-x-auto rounded border">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-muted/50 text-muted-foreground">
                          <tr>
                            <th className="px-3 py-2">Ticker / Security</th>
                            <th className="px-3 py-2 text-right">Quantity</th>
                            <th className="px-3 py-2 text-right">Avg Cost Basis</th>
                            <th className="px-3 py-2">Currency</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y">
                          {holdings.map((h) => {
                            const sec = securities.find((s) => s.id === h.security_id);
                            return (
                              <tr key={h.id}>
                                <td className="px-3 py-2 font-medium">
                                  {sec ? `${sec.ticker} (${sec.exchange})` : h.security_id}
                                </td>
                                <td className="px-3 py-2 text-right font-mono">
                                  {String(h.quantity)}
                                </td>
                                <td className="px-3 py-2 text-right font-mono">
                                  {h.average_purchase_price
                                    ? String(h.average_purchase_price)
                                    : "—"}
                                </td>
                                <td className="px-3 py-2 font-mono">{h.currency}</td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function PortfoliosPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <PortfoliosContent />
      </RequireAuth>
    </AppShell>
  );
}
