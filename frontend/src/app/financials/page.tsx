"use client";

import React, { useEffect, useState } from "react";
import { BarChart3, Building2, Globe, LineChart } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { AppShell } from "@/components/layout/app-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { TableSkeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { listCompanies } from "@/services/data";
import {
  listEconomicIndicators,
  listFinancialMetrics,
  listFinancialStatements,
  listMarketData,
  type EconomicIndicatorRow,
  type FinancialMetricRow,
  type FinancialStatementRow,
  type MarketDataRow,
} from "@/services/financial-explorer";
import type { Company } from "@/types/data";

function FinancialsContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [tab, setTab] = useState("statements");
  const [companies, setCompanies] = useState<Company[]>([]);
  const [statements, setStatements] = useState<FinancialStatementRow[]>([]);
  const [metrics, setMetrics] = useState<FinancialMetricRow[]>([]);
  const [marketData, setMarketData] = useState<MarketDataRow[]>([]);
  const [economic, setEconomic] = useState<EconomicIndicatorRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeWorkspace) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.all([
      listCompanies(activeWorkspace.id).catch(() => ({ items: [] })),
      listFinancialStatements(activeWorkspace.id).catch(() => ({ items: [] })),
      listFinancialMetrics(activeWorkspace.id).catch(() => ({ items: [] })),
      listMarketData(activeWorkspace.id).catch(() => ({ items: [] })),
      listEconomicIndicators(activeWorkspace.id).catch(() => ({ items: [] })),
    ])
      .then(([c, s, m, md, ec]) => {
        if (cancelled) return;
        setCompanies(c.items);
        setStatements(s.items);
        setMetrics(m.items);
        setMarketData(md.items);
        setEconomic(ec.items);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load financial datasets.");
        }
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
          <CardDescription>
            Select a workspace to explore normalized financial data.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const companyNameMap = new Map(companies.map((c) => [c.id, c.name]));

  const statementCols: Array<DataTableColumn<FinancialStatementRow>> = [
    {
      key: "company",
      header: "Company",
      sortValue: (r) => companyNameMap.get(r.company_id) ?? r.company_id,
      render: (r) => (
        <span className="font-medium text-foreground">
          {companyNameMap.get(r.company_id) ?? r.company_id.slice(0, 8)}
        </span>
      ),
    },
    {
      key: "statement_type",
      header: "Statement",
      sortValue: (r) => r.statement_type,
      render: (r) => <Badge variant="outline">{r.statement_type}</Badge>,
    },
    {
      key: "period",
      header: "Fiscal Period",
      sortValue: (r) => `${r.fiscal_year}-${r.fiscal_period}`,
      render: (r) => (
        <span className="font-mono">
          FY{r.fiscal_year} {r.fiscal_period}
        </span>
      ),
    },
    {
      key: "revenue",
      header: "Revenue",
      align: "right",
      sortValue: (r) => Number(r.revenue ?? 0),
      render: (r) => (
        <span className="font-mono">{r.revenue != null ? `${r.revenue} ${r.currency}` : "—"}</span>
      ),
    },
    {
      key: "operating_income",
      header: "Op. Income",
      align: "right",
      sortValue: (r) => Number(r.operating_income ?? 0),
      render: (r) => (
        <span className="font-mono">{r.operating_income != null ? r.operating_income : "—"}</span>
      ),
    },
    {
      key: "net_income",
      header: "Net Income",
      align: "right",
      sortValue: (r) => Number(r.net_income ?? 0),
      render: (r) => <span className="font-mono">{r.net_income ?? "—"}</span>,
    },
  ];

  const metricCols: Array<DataTableColumn<FinancialMetricRow>> = [
    {
      key: "company",
      header: "Company",
      sortValue: (r) => companyNameMap.get(r.company_id) ?? r.company_id,
      render: (r) => companyNameMap.get(r.company_id) ?? r.company_id.slice(0, 8),
    },
    {
      key: "metric_code",
      header: "Canonical Code",
      sortValue: (r) => r.metric_code,
      render: (r) => <span className="font-mono font-semibold">{r.metric_code}</span>,
    },
    {
      key: "metric_name",
      header: "Metric",
      sortValue: (r) => r.metric_name,
      render: (r) => r.metric_name,
    },
    {
      key: "period",
      header: "Period",
      sortValue: (r) => `${r.fiscal_year}-${r.fiscal_period}`,
      render: (r) => (
        <span className="font-mono">
          FY{r.fiscal_year} {r.fiscal_period}
        </span>
      ),
    },
    {
      key: "value",
      header: "Value",
      align: "right",
      sortValue: (r) => Number(r.value),
      render: (r) => (
        <span className="font-mono font-medium">
          {r.value} {r.unit}
        </span>
      ),
    },
  ];

  const marketCols: Array<DataTableColumn<MarketDataRow>> = [
    {
      key: "observation_date",
      header: "Date",
      sortValue: (r) => r.observation_date,
      render: (r) => <span className="font-mono">{r.observation_date}</span>,
    },
    {
      key: "security_id",
      header: "Security",
      render: (r) => <span className="font-mono">{r.symbol ?? r.security_id.slice(0, 8)}</span>,
    },
    {
      key: "close_price",
      header: "Close",
      align: "right",
      sortValue: (r) => Number(r.close_price ?? 0),
      render: (r) => (
        <span className="font-mono">
          {r.close_price ?? "—"} {r.currency}
        </span>
      ),
    },
    {
      key: "volume",
      header: "Volume",
      align: "right",
      sortValue: (r) => r.volume ?? 0,
      render: (r) => (
        <span className="font-mono">{r.volume != null ? r.volume.toLocaleString() : "—"}</span>
      ),
    },
  ];

  const econCols: Array<DataTableColumn<EconomicIndicatorRow>> = [
    {
      key: "indicator_code",
      header: "Series",
      sortValue: (r) => r.indicator_code,
      render: (r) => <span className="font-mono font-semibold">{r.indicator_code}</span>,
    },
    {
      key: "indicator_name",
      header: "Indicator",
      sortValue: (r) => r.indicator_name,
      render: (r) => r.indicator_name,
    },
    {
      key: "geography",
      header: "Geography",
      sortValue: (r) => r.geography,
      render: (r) => <Badge variant="outline">{r.geography}</Badge>,
    },
    {
      key: "observation_date",
      header: "Observation",
      sortValue: (r) => r.observation_date,
      render: (r) => <span className="font-mono">{r.observation_date}</span>,
    },
    {
      key: "value",
      header: "Value",
      align: "right",
      sortValue: (r) => Number(r.value),
      render: (r) => (
        <span className="font-mono font-medium">
          {r.value} {r.unit}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          Financial &amp; Macro Explorer
        </h1>
        <p className="text-sm text-muted-foreground">
          Inspect workspace-scoped normalized financial statements, canonical metrics, market
          prices, &amp; macroeconomic series.
        </p>
      </div>

      {error ? <Alert variant="destructive">{error}</Alert> : null}

      {loading ? (
        <TableSkeleton rows={6} />
      ) : (
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList>
            <TabsTrigger value="statements">
              <Building2 className="h-3.5 w-3.5" aria-hidden="true" />
              Statements ({statements.length})
            </TabsTrigger>
            <TabsTrigger value="metrics">
              <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
              Metrics ({metrics.length})
            </TabsTrigger>
            <TabsTrigger value="market">
              <LineChart className="h-3.5 w-3.5" aria-hidden="true" />
              Market Data ({marketData.length})
            </TabsTrigger>
            <TabsTrigger value="economic">
              <Globe className="h-3.5 w-3.5" aria-hidden="true" />
              Economic Indicators ({economic.length})
            </TabsTrigger>
          </TabsList>

          <TabsContent value="statements">
            <DataTable
              data={statements}
              columns={statementCols}
              rowKey={(r) => r.id}
              searchPlaceholder="Filter statements by type or period..."
              searchFilter={(r, q) =>
                r.statement_type.toLowerCase().includes(q) ||
                String(r.fiscal_year).includes(q) ||
                (companyNameMap.get(r.company_id) ?? "").toLowerCase().includes(q)
              }
              emptyMessage="No normalized financial statements stored in this workspace yet."
            />
          </TabsContent>

          <TabsContent value="metrics">
            <DataTable
              data={metrics}
              columns={metricCols}
              rowKey={(r) => r.id}
              searchPlaceholder="Search by metric code or name..."
              searchFilter={(r, q) =>
                r.metric_code.toLowerCase().includes(q) || r.metric_name.toLowerCase().includes(q)
              }
              emptyMessage="No normalized financial metrics stored in this workspace yet."
            />
          </TabsContent>

          <TabsContent value="market">
            <DataTable
              data={marketData}
              columns={marketCols}
              rowKey={(r) => r.id}
              emptyMessage="No market price observations recorded in this workspace yet."
            />
          </TabsContent>

          <TabsContent value="economic">
            <DataTable
              data={economic}
              columns={econCols}
              rowKey={(r) => r.id}
              searchPlaceholder="Filter indicators by series or geography..."
              searchFilter={(r, q) =>
                r.indicator_code.toLowerCase().includes(q) ||
                r.indicator_name.toLowerCase().includes(q) ||
                r.geography.toLowerCase().includes(q)
              }
              emptyMessage="No economic indicator series recorded in this workspace yet."
            />
          </TabsContent>
        </Tabs>
      )}
    </div>
  );
}

export default function FinancialsPage(): React.JSX.Element {
  return (
    <RequireAuth>
      <AppShell>
        <FinancialsContent />
      </AppShell>
    </RequireAuth>
  );
}
