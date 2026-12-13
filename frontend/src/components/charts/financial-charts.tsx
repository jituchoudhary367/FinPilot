"use client";

import React from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export interface SeriesPoint {
  label: string;
  value: number;
  unit?: string;
  currency?: string | null;
}

export function SparklineChartCard({
  title,
  subtitle,
  points,
  unitLabel,
  emptyMessage,
}: {
  title: string;
  subtitle?: string;
  points: SeriesPoint[];
  unitLabel?: string;
  emptyMessage: string;
}): React.JSX.Element {
  if (points.length === 0) {
    return (
      <div className="rounded-lg border border-dashed bg-muted/20 p-4 text-sm text-muted-foreground">
        <p className="font-medium text-foreground">{title}</p>
        <p className="mt-1 text-xs">{emptyMessage}</p>
      </div>
    );
  }

  const chartData = points.map((p) => ({
    label: p.label,
    value: p.value,
    unit: p.unit ?? unitLabel ?? "",
  }));

  return (
    <div className="rounded-lg border bg-card p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h4 className="text-sm font-semibold text-foreground">{title}</h4>
          {subtitle ? <p className="text-xs text-muted-foreground">{subtitle}</p> : null}
        </div>
        {unitLabel ? (
          <span className="rounded bg-muted px-2 py-0.5 font-mono text-[11px] font-medium text-muted-foreground">
            Unit: {unitLabel}
          </span>
        ) : null}
      </div>

      <div className="mt-3 h-44 w-full" role="img" aria-label={`${title} trend chart`}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id="finpilotAreaFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="hsl(var(--chart-1))" stopOpacity={0.28} />
                <stop offset="95%" stopColor="hsl(var(--chart-1))" stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
            <XAxis
              dataKey="label"
              tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
              tickLine={false}
              axisLine={{ stroke: "hsl(var(--border))" }}
            />
            <YAxis
              tick={{ fontSize: 11, fill: "hsl(var(--muted-foreground))" }}
              tickLine={false}
              axisLine={false}
              width={54}
            />
            <Tooltip
              contentStyle={{
                backgroundColor: "hsl(var(--popover))",
                borderColor: "hsl(var(--border))",
                borderRadius: "8px",
                fontSize: "12px",
                color: "hsl(var(--popover-foreground))",
              }}
              formatter={(val: unknown) => {
                const num = typeof val === "number" ? val : Number(val ?? 0);
                return [
                  `${num.toLocaleString(undefined, { maximumFractionDigits: 4 })}${
                    unitLabel ? ` ${unitLabel}` : ""
                  }`,
                  title,
                ];
              }}
            />
            <Area
              type="monotone"
              dataKey="value"
              stroke="hsl(var(--chart-1))"
              strokeWidth={2}
              fill="url(#finpilotAreaFill)"
              activeDot={{ r: 4 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-3 max-h-40 overflow-auto rounded border">
        <table className="w-full text-left text-xs">
          <thead className="bg-muted/50 text-muted-foreground">
            <tr>
              <th className="px-2.5 py-1.5 font-medium">Period / Date</th>
              <th className="px-2.5 py-1.5 text-right font-medium">Value</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {points.map((pt, i) => (
              <tr key={`${pt.label}-${i}`}>
                <td className="px-2.5 py-1.5 font-mono text-[11px]">{pt.label}</td>
                <td className="px-2.5 py-1.5 text-right font-mono font-medium tabular-nums">
                  {pt.value.toLocaleString(undefined, { maximumFractionDigits: 4 })}
                  {pt.unit ? ` ${pt.unit}` : unitLabel ? ` ${unitLabel}` : ""}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export interface HorizontalBarEntry {
  label: string;
  value?: number;
  displayValue?: string;
  numericPercent?: number;
  valueText?: string;
}

export function HorizontalBarBreakdown({
  title,
  entries,
  emptyMessage = "No breakdown data available.",
}: {
  title: string;
  entries: HorizontalBarEntry[];
  emptyMessage?: string;
}): React.JSX.Element {
  if (entries.length === 0) {
    return (
      <div className="rounded-lg border border-dashed bg-muted/20 p-4 text-sm text-muted-foreground">
        <p className="font-medium text-foreground">{title}</p>
        <p className="mt-1 text-xs">{emptyMessage}</p>
      </div>
    );
  }

  const normalized = entries.map((e) => ({
    label: e.label,
    value: e.value ?? e.numericPercent ?? 0,
    displayValue: e.displayValue ?? e.valueText ?? String(e.value ?? e.numericPercent ?? 0),
  }));
  const max = Math.max(...normalized.map((e) => Math.abs(e.value)), 1);

  return (
    <div className="rounded-lg border bg-card p-4">
      <h4 className="text-sm font-semibold text-foreground">{title}</h4>
      {normalized.length >= 2 ? (
        <div className="mt-3 h-40 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={normalized}
              layout="vertical"
              margin={{ top: 4, right: 16, left: 4, bottom: 4 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" horizontal={false} />
              <XAxis
                type="number"
                tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }}
                tickLine={false}
              />
              <YAxis
                type="category"
                dataKey="label"
                width={96}
                tick={{ fontSize: 11, fill: "hsl(var(--foreground))" }}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "hsl(var(--popover))",
                  borderColor: "hsl(var(--border))",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
              />
              <Bar dataKey="value" fill="hsl(var(--chart-2))" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : null}
      <div className="mt-3 space-y-2.5">
        {normalized.map((entry) => {
          const pct = Math.min(100, Math.max(4, (Math.abs(entry.value) / max) * 100));
          return (
            <div key={entry.label} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-foreground">{entry.label}</span>
                <span className="font-mono tabular-nums text-muted-foreground">
                  {entry.displayValue}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full rounded-full bg-primary transition-all"
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
