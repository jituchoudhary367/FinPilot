"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Database, ExternalLink } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { formatDateTime, QAStatusBadge } from "@/components/common/status-badges";
import { AppShell } from "@/components/layout/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { listCompanies, listEvidence, listSources } from "@/services/data";
import type { Company, EvidenceRecord, SourceRecord } from "@/types/data";

function DataSourcesContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [evidence, setEvidence] = useState<EvidenceRecord[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!activeWorkspace) return;
    let cancelled = false;
    setLoading(true);
    Promise.all([
      listSources(activeWorkspace.id).catch(() => ({ items: [] })),
      listCompanies(activeWorkspace.id).catch(() => ({ items: [] })),
      listEvidence(activeWorkspace.id).catch(() => ({ items: [] })),
    ]).then(([s, c, e]) => {
      if (cancelled) return;
      setSources(s.items);
      setCompanies(c.items);
      setEvidence(e.items);
      setLoading(false);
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
          <CardDescription>Select a workspace to inspect data sources & evidence.</CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Data Sources & Evidence Registry
        </h1>
        <p className="text-sm text-muted-foreground">
          Registered institutional data providers, trust tiers, workspace companies, & provenance
          records.
        </p>
      </div>

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading registry data...</p>
      ) : (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Database className="h-4 w-4 text-slate-700" aria-hidden="true" />
                Trusted Data Sources ({sources.length})
              </CardTitle>
            </CardHeader>
            <CardContent className="grid gap-3 md:grid-cols-2">
              {sources.map((src) => (
                <div key={src.id} className="space-y-1 rounded-lg border p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{src.name}</span>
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
              <CardTitle className="text-base">Workspace Companies ({companies.length})</CardTitle>
            </CardHeader>
            <CardContent className="grid gap-3 text-xs sm:grid-cols-3">
              {companies.map((c) => (
                <div key={c.id} className="rounded-lg border p-3">
                  <p className="font-semibold text-slate-900">{c.name}</p>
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
                    <p className="font-semibold text-slate-900">{ev.title ?? ev.evidence_type}</p>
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
        </div>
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
