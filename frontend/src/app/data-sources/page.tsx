"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  CheckCircle2,
  Database,
  ExternalLink,
  Plug,
  PowerOff,
  RefreshCw,
  Server,
  Wrench,
} from "lucide-react";
import { toast } from "sonner";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { formatDateTime, QAStatusBadge } from "@/components/common/status-badges";
import { AppShell } from "@/components/layout/app-shell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { TableSkeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { listCompanies, listEvidence, listSources } from "@/services/data";
import {
  approveMCPTool,
  connectMCPServer,
  disableMCPTool,
  disconnectMCPServer,
  discoverMCPServerTools,
  getMCPTelemetry,
  listMCPExecutions,
  listMCPServers,
  listMCPTools,
  type MCPExecutionRecord,
  type MCPServer,
  type MCPTelemetrySummary,
  type MCPTool,
} from "@/services/mcp";
import type { Company, EvidenceRecord, SourceRecord } from "@/types/data";

function DataSourcesContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [tab, setTab] = useState("registry");
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [evidence, setEvidence] = useState<EvidenceRecord[]>([]);
  const [servers, setServers] = useState<MCPServer[]>([]);
  const [tools, setTools] = useState<MCPTool[]>([]);
  const [executions, setExecutions] = useState<MCPExecutionRecord[]>([]);
  const [telemetry, setTelemetry] = useState<MCPTelemetrySummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);

  const canManageMcp =
    activeWorkspace?.current_user_role === "owner" ||
    activeWorkspace?.current_user_role === "admin";

  const loadAll = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const [s, c, e, srv, tls, exs, tel] = await Promise.all([
        listSources(activeWorkspace.id).catch(() => ({ items: [] })),
        listCompanies(activeWorkspace.id).catch(() => ({ items: [] })),
        listEvidence(activeWorkspace.id).catch(() => ({ items: [] })),
        listMCPServers(activeWorkspace.id).catch(() => ({ items: [] })),
        listMCPTools(activeWorkspace.id).catch(() => ({ items: [] })),
        listMCPExecutions(activeWorkspace.id).catch(() => ({ items: [] })),
        getMCPTelemetry(activeWorkspace.id).catch(() => null),
      ]);
      setSources(s.items);
      setCompanies(c.items);
      setEvidence(e.items);
      setServers(srv.items);
      setTools(tls.items);
      setExecutions(exs.items);
      setTelemetry(tel);
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function runServerAction(
    id: string,
    fn: () => Promise<unknown>,
    successMsg: string
  ): Promise<void> {
    if (busyId) return;
    setBusyId(id);
    try {
      await fn();
      toast.success(successMsg);
      await loadAll();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "MCP operation failed.");
    } finally {
      setBusyId(null);
    }
  }

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
          <CardDescription>
            Select a workspace to inspect data sources &amp; MCP Gateway.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const execCols: Array<DataTableColumn<MCPExecutionRecord>> = [
    {
      key: "requested_at",
      header: "Timestamp",
      sortValue: (r) => r.requested_at,
      render: (r) => <span className="font-mono">{formatDateTime(r.requested_at)}</span>,
    },
    {
      key: "provider_code",
      header: "Provider",
      sortValue: (r) => r.provider_code,
      render: (r) => <Badge variant="outline">{r.provider_code}</Badge>,
    },
    {
      key: "agent_identity",
      header: "Agent",
      sortValue: (r) => r.agent_identity,
      render: (r) => <span className="font-mono">{r.agent_identity}</span>,
    },
    {
      key: "execution_status",
      header: "Status",
      sortValue: (r) => r.execution_status,
      render: (r) => <QAStatusBadge status={r.execution_status} />,
    },
    {
      key: "cache_status",
      header: "Cache",
      render: (r) => <span className="font-mono text-muted-foreground">{r.cache_status}</span>,
    },
    {
      key: "duration_ms",
      header: "Latency",
      align: "right",
      sortValue: (r) => r.duration_ms,
      render: (r) => <span className="font-mono">{Math.round(r.duration_ms)} ms</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Data Sources &amp; MCP Gateway
          </h1>
          <p className="text-sm text-muted-foreground">
            Registered institutional data providers, evidence provenance, MCP servers, &amp; tool
            governance.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void loadAll()} className="gap-1.5">
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh
        </Button>
      </div>

      {telemetry ? (
        <div className="grid gap-3 sm:grid-cols-4">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Total MCP Calls</CardDescription>
              <CardTitle className="font-mono text-xl tabular-nums">
                {telemetry.total_executions}
              </CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Succeeded</CardDescription>
              <CardTitle className="font-mono text-xl tabular-nums text-emerald-600">
                {telemetry.success_count}
              </CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Cache Hit Ratio</CardDescription>
              <CardTitle className="font-mono text-xl tabular-nums">
                {(telemetry.cache_hit_ratio * 100).toFixed(1)}%
              </CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>p95 Latency</CardDescription>
              <CardTitle className="font-mono text-xl tabular-nums">
                {Math.round(telemetry.p95_duration_ms)} ms
              </CardTitle>
            </CardHeader>
          </Card>
        </div>
      ) : null}

      {loading ? (
        <TableSkeleton rows={6} />
      ) : (
        <Tabs value={tab} onValueChange={setTab}>
          <TabsList>
            <TabsTrigger value="registry">
              <Database className="h-3.5 w-3.5" aria-hidden="true" />
              Sources &amp; Evidence ({sources.length + evidence.length})
            </TabsTrigger>
            <TabsTrigger value="servers">
              <Server className="h-3.5 w-3.5" aria-hidden="true" />
              MCP Servers ({servers.length})
            </TabsTrigger>
            <TabsTrigger value="tools">
              <Wrench className="h-3.5 w-3.5" aria-hidden="true" />
              Governed Tools ({tools.length})
            </TabsTrigger>
            <TabsTrigger value="executions">
              <Activity className="h-3.5 w-3.5" aria-hidden="true" />
              Executions ({executions.length})
            </TabsTrigger>
          </TabsList>

          <TabsContent value="registry" className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Database className="h-4 w-4 text-primary" aria-hidden="true" />
                  Trusted Data Sources ({sources.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="grid gap-3 md:grid-cols-2">
                {sources.map((src) => (
                  <div key={src.id} className="space-y-1 rounded-lg border p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-foreground">{src.name}</span>
                      <Badge variant="outline">{src.trust_tier}</Badge>
                    </div>
                    <p className="text-muted-foreground">
                      {src.provider_code} · {src.source_type} ·{" "}
                      {src.is_official_provider ? "Official Provider" : "Secondary Provider"}
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Workspace Companies ({companies.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="grid gap-3 text-xs sm:grid-cols-3">
                {companies.map((c) => (
                  <div key={c.id} className="rounded-lg border p-3">
                    <p className="font-semibold text-foreground">{c.name}</p>
                    <p className="text-muted-foreground">
                      {c.sector} · {c.exchange} ({c.currency})
                    </p>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">
                  Provenance Evidence Catalog ({evidence.length})
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {evidence.map((ev) => (
                  <div
                    key={ev.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"
                  >
                    <div className="space-y-0.5">
                      <p className="font-semibold text-foreground">
                        {ev.title ?? ev.evidence_type}
                      </p>
                      <p className="text-muted-foreground">
                        {ev.evidence_type} · Retrieved {formatDateTime(ev.retrieval_timestamp)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <QAStatusBadge status={ev.validation_status} />
                      <Link href={`/evidence/${ev.id}`}>
                        <Button size="sm" variant="outline" className="gap-1">
                          Inspect
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </Button>
                      </Link>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="servers" className="space-y-4">
            {!canManageMcp ? (
              <Alert variant="info">
                Read-only view: workspace Owner or Admin role is required to connect, disconnect, or
                trigger MCP tool discovery.
              </Alert>
            ) : null}

            {servers.length === 0 ? (
              <EmptyState
                icon={Server}
                title="No MCP Servers Registered"
                description="Register external data provider adapters via the MCP Gateway API to enable governed tool discovery."
              />
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {servers.map((srv) => (
                  <Card key={srv.id}>
                    <CardHeader className="pb-3">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <CardTitle className="text-base">{srv.name}</CardTitle>
                          <CardDescription className="font-mono text-xs">
                            {srv.provider_code} · {srv.transport_type} · {srv.trust_tier}
                          </CardDescription>
                        </div>
                        <Badge variant="outline" className="capitalize">
                          {srv.status}
                        </Badge>
                      </div>
                    </CardHeader>
                    <CardContent className="space-y-3 text-xs">
                      <p className="text-muted-foreground">{srv.description}</p>
                      <div className="flex flex-wrap gap-3 font-mono text-[11px] text-muted-foreground">
                        <span>Circuit: {srv.circuit_state}</span>
                        <span>Rate: {srv.rate_limit_per_minute}/min</span>
                        <span>Failures: {srv.failure_count}</span>
                      </div>
                      {srv.last_error ? <Alert variant="warning">{srv.last_error}</Alert> : null}
                      {canManageMcp ? (
                        <div className="flex flex-wrap gap-2 pt-1">
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={busyId === srv.id}
                            onClick={() =>
                              void runServerAction(
                                srv.id,
                                () => connectMCPServer(activeWorkspace.id, srv.id),
                                `Connected ${srv.name}`
                              )
                            }
                            className="gap-1"
                          >
                            <Plug className="h-3.5 w-3.5" />
                            Connect
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={busyId === srv.id}
                            onClick={() =>
                              void runServerAction(
                                srv.id,
                                () => discoverMCPServerTools(activeWorkspace.id, srv.id),
                                `Completed tool discovery for ${srv.name}`
                              )
                            }
                            className="gap-1"
                          >
                            <Wrench className="h-3.5 w-3.5" />
                            Discover Tools
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            disabled={busyId === srv.id}
                            onClick={() =>
                              void runServerAction(
                                srv.id,
                                () => disconnectMCPServer(activeWorkspace.id, srv.id),
                                `Disconnected ${srv.name}`
                              )
                            }
                            className="gap-1 text-muted-foreground"
                          >
                            <PowerOff className="h-3.5 w-3.5" />
                            Disconnect
                          </Button>
                        </div>
                      ) : null}
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>

          <TabsContent value="tools" className="space-y-4">
            {tools.length === 0 ? (
              <EmptyState
                icon={Wrench}
                title="No Discovered MCP Tools"
                description="Run tool discovery on a connected MCP server to inspect schemas and approve read-only tools."
              />
            ) : (
              <div className="space-y-3">
                {tools.map((tool) => (
                  <Card key={tool.id}>
                    <CardContent className="flex flex-wrap items-center justify-between gap-4 p-4 text-xs">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-sm font-semibold text-foreground">
                            {tool.tool_name}
                          </span>
                          <Badge variant="outline">{tool.provider_code}</Badge>
                          <Badge variant="outline">{tool.access_mode}</Badge>
                          <QAStatusBadge status={tool.approval_status} />
                        </div>
                        <p className="text-muted-foreground">
                          {tool.description ?? "No tool description provided."}
                        </p>
                        <p className="font-mono text-[11px] text-muted-foreground">
                          Schema: {tool.schema_fingerprint.slice(0, 12)}… · Category:{" "}
                          {tool.data_category}
                        </p>
                      </div>
                      {canManageMcp ? (
                        <div className="flex items-center gap-2">
                          {tool.approval_status !== "approved" ? (
                            <Button
                              size="sm"
                              disabled={busyId === tool.id}
                              onClick={() =>
                                void runServerAction(
                                  tool.id,
                                  () => approveMCPTool(activeWorkspace.id, tool.id),
                                  `Approved tool ${tool.tool_name}`
                                )
                              }
                              className="gap-1"
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Approve
                            </Button>
                          ) : (
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={busyId === tool.id}
                              onClick={() =>
                                void runServerAction(
                                  tool.id,
                                  () => disableMCPTool(activeWorkspace.id, tool.id),
                                  `Disabled tool ${tool.tool_name}`
                                )
                              }
                            >
                              Disable
                            </Button>
                          )}
                        </div>
                      ) : null}
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>

          <TabsContent value="executions">
            <DataTable
              data={executions}
              columns={execCols}
              rowKey={(r) => r.id}
              searchPlaceholder="Filter executions by provider or agent..."
              searchFilter={(r, q) =>
                r.provider_code.toLowerCase().includes(q) ||
                r.agent_identity.toLowerCase().includes(q) ||
                r.execution_status.toLowerCase().includes(q)
              }
              emptyMessage="No MCP gateway tool executions recorded yet."
            />
          </TabsContent>
        </Tabs>
      )}
    </div>
  );
}

export default function DataSourcesPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <DataSourcesContent />
      </RequireAuth>
    </AppShell>
  );
}
