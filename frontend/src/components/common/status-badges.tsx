"use client";

import React from "react";
import { Badge } from "@/components/ui/badge";

const WORKFLOW_STYLES: Record<string, string> = {
  completed: "border-emerald-200 bg-emerald-50 text-emerald-800",
  succeeded: "border-emerald-200 bg-emerald-50 text-emerald-800",
  running: "border-sky-200 bg-sky-50 text-sky-800",
  queued: "border-sky-200 bg-sky-50 text-sky-800",
  planned: "border-slate-200 bg-slate-100 text-slate-700",
  created: "border-slate-200 bg-slate-100 text-slate-700",
  pending: "border-slate-200 bg-slate-100 text-slate-700",
  partially_completed: "border-amber-200 bg-amber-50 text-amber-800",
  retrying: "border-amber-200 bg-amber-50 text-amber-800",
  skipped: "border-slate-200 bg-slate-50 text-slate-500",
  failed: "border-rose-200 bg-rose-50 text-rose-800",
  cancelled: "border-slate-300 bg-slate-100 text-slate-600",
};

const QA_STYLES: Record<string, string> = {
  passed: "border-emerald-200 bg-emerald-50 text-emerald-800",
  verified: "border-emerald-200 bg-emerald-50 text-emerald-800",
  validated: "border-emerald-200 bg-emerald-50 text-emerald-800",
  passed_with_warnings: "border-amber-200 bg-amber-50 text-amber-800",
  partially_verified: "border-amber-200 bg-amber-50 text-amber-800",
  failed: "border-rose-300 bg-rose-50 text-rose-900",
  contradicted: "border-rose-300 bg-rose-50 text-rose-900",
  unsupported: "border-rose-200 bg-rose-50 text-rose-800",
  blocked: "border-rose-300 bg-rose-50 text-rose-900",
  pending: "border-slate-200 bg-slate-100 text-slate-700",
  unverifiable: "border-slate-200 bg-slate-100 text-slate-700",
};

export function WorkflowStatusBadge({
  status,
}: {
  status: string | null | undefined;
}): React.JSX.Element {
  const key = (status ?? "pending").toLowerCase();
  const cls = WORKFLOW_STYLES[key] ?? "border-slate-200 bg-slate-50 text-slate-700";
  return (
    <Badge variant="outline" className={`capitalize ${cls}`}>
      {key.replaceAll("_", " ")}
    </Badge>
  );
}

export function QAStatusBadge({
  status,
}: {
  status: string | null | undefined;
}): React.JSX.Element {
  const key = (status ?? "pending").toLowerCase();
  const cls = QA_STYLES[key] ?? "border-slate-200 bg-slate-50 text-slate-700";
  const label =
    key === "passed_with_warnings"
      ? "QA Warnings"
      : key === "passed"
        ? "QA Passed"
        : key === "failed"
          ? "QA Failed"
          : `QA ${key.replaceAll("_", " ")}`;
  return (
    <Badge variant="outline" className={cls}>
      {label}
    </Badge>
  );
}

export function formatCategoryLabel(category: string): string {
  return category
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
