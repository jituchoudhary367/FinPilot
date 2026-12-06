"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, ShieldCheck } from "lucide-react";

import { useAuth } from "@/components/auth/auth-provider";
import { RequireAuth } from "@/components/auth/require-auth";
import { formatDateTime, QAStatusBadge } from "@/components/common/status-badges";
import { AppShell } from "@/components/layout/app-shell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getEvidenceDetail } from "@/services/data";
import type { EvidenceRecord } from "@/types/data";

function EvidenceDetailContent(): React.JSX.Element {
  const { activeWorkspace } = useAuth();
  const params = useParams<{ evidenceId: string }>();
  const evidenceId = params?.evidenceId ?? "";

  const [record, setRecord] = useState<EvidenceRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeWorkspace || !evidenceId) return;
    setLoading(true);
    getEvidenceDetail(activeWorkspace.id, evidenceId)
      .then((res) => {
        setRecord(res);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Evidence record not found"))
      .finally(() => setLoading(false));
  }, [activeWorkspace, evidenceId]);

  if (!activeWorkspace) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>No Active Workspace</CardTitle>
        </CardHeader>
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Link
        href="/data-sources"
        className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to Data Sources & Evidence
      </Link>

      {loading ? (
        <p className="text-sm text-muted-foreground">Loading provenance record...</p>
      ) : error || !record ? (
        <Card>
          <CardHeader>
            <CardTitle>Evidence Unavailable</CardTitle>
            <CardDescription>{error}</CardDescription>
          </CardHeader>
        </Card>
      ) : (
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-emerald-700" aria-hidden="true" />
                {record.title ?? record.evidence_type}
              </CardTitle>
              <QAStatusBadge status={record.validation_status} />
            </div>
            <CardDescription>
              Evidence ID: <span className="font-mono">{record.id}</span>
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="grid gap-3 rounded-lg border bg-slate-50 p-4 sm:grid-cols-2">
              <div>
                <p className="text-muted-foreground">Evidence Type</p>
                <p className="font-medium">{record.evidence_type}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Entity Scope</p>
                <p className="font-medium">
                  {record.entity_type} {record.entity_id ? `(${record.entity_id})` : ""}
                </p>
              </div>
              <div>
                <p className="text-muted-foreground">Publication Date</p>
                <p className="font-medium">{record.publication_date ?? "N/A"}</p>
              </div>
              <div>
                <p className="text-muted-foreground">Retrieval Timestamp</p>
                <p className="font-medium">{formatDateTime(record.retrieval_timestamp)}</p>
              </div>
              <div className="sm:col-span-2">
                <p className="text-muted-foreground">Content Hash (SHA-256)</p>
                <p className="break-all font-mono">{record.content_hash ?? "Not computed"}</p>
              </div>
            </div>

            {record.excerpt ? (
              <div className="space-y-1">
                <h4 className="font-semibold text-slate-900">Verified Excerpt</h4>
                <blockquote className="rounded-lg border bg-white p-3 text-slate-700">
                  {record.excerpt}
                </blockquote>
              </div>
            ) : null}

            {record.source_url ? (
              <p>
                Source URL:{" "}
                <a
                  href={record.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-blue-700 underline"
                >
                  {record.source_url}
                </a>
              </p>
            ) : null}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

export default function EvidenceDetailPage(): React.JSX.Element {
  return (
    <AppShell>
      <RequireAuth>
        <EvidenceDetailContent />
      </RequireAuth>
    </AppShell>
  );
}
