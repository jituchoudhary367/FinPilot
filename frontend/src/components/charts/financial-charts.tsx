"use client";

import React from "react";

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
      <div className="rounded-lg border border-dashed bg-slate-50/70 p-4 text-sm text-muted-foreground">
        <p className="font-medium text-foreground">{title}</p>
        <p className="mt-1">{emptyMessage}</p>
      </div>
    );
  }

  const values = points.map((p) => p.value);
  const minVal = Math.min(...values);
  const maxVal = Math.max(...values);
  const span = maxVal - minVal || 1;
  const width = 520;
  const height = 150;
  const padX = 16;
  const padY = 18;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const coords = points.map((p, idx) => {
    const x = points.length === 1 ? padX + innerW / 2 : padX + (idx / (points.length - 1)) * innerW;
    const y = padY + innerH - ((p.value - minVal) / span) * innerH;
    return { ...p, x, y };
  });

  const polylinePoints = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");

  return (
    <div className="rounded-lg border bg-white p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h4 className="text-sm font-semibold text-foreground">{title}</h4>
          {subtitle ? <p className="text-xs text-muted-foreground">{subtitle}</p> : null}
        </div>
        {unitLabel ? (
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
            Unit: {unitLabel}
          </span>
        ) : null}
      </div>

      <div className="mt-3 overflow-x-auto">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="h-36 w-full min-w-[320px]"
          role="img"
          aria-label={`${title} trend chart`}
        >
          <line
            x1={padX}
            y1={height - padY}
            x2={width - padX}
            y2={height - padY}
            stroke="#e2e8f0"
            strokeWidth="1"
          />
          {coords.length > 1 ? (
            <polyline fill="none" stroke="#0f172a" strokeWidth="2.2" points={polylinePoints} />
          ) : null}
          {coords.map((pt, i) => (
            <circle key={`${pt.label}-${i}`} cx={pt.x} cy={pt.y} r="3.5" fill="#2563eb">
              <title>{`${pt.label}: ${pt.value}${unitLabel ? ` ${unitLabel}` : ""}`}</title>
            </circle>
          ))}
        </svg>
      </div>

      <div className="mt-3 max-h-40 overflow-auto rounded border">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-muted-foreground">
            <tr>
              <th className="px-2.5 py-1.5 font-medium">Period / Date</th>
              <th className="px-2.5 py-1.5 text-right font-medium">Value</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {points.map((pt, i) => (
              <tr key={`${pt.label}-${i}`}>
                <td className="px-2.5 py-1.5 font-mono text-[11px]">{pt.label}</td>
                <td className="px-2.5 py-1.5 text-right font-mono font-medium">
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

export function HorizontalBarBreakdown({
  title,
  entries,
  subtitle,
}: {
  title: string;
  entries: Array<{ label: string; valueText: string; numericPercent: number }>;
  subtitle?: string;
}): React.JSX.Element {
  if (entries.length === 0) {
    return (
      <div className="rounded-lg border border-dashed bg-slate-50/70 p-4 text-sm text-muted-foreground">
        <p className="font-medium text-foreground">{title}</p>
        <p className="mt-1">No persisted breakdown data available.</p>
      </div>
    );
  }
  return (
    <div className="rounded-lg border bg-white p-4">
      <h4 className="text-sm font-semibold text-foreground">{title}</h4>
      {subtitle ? <p className="text-xs text-muted-foreground">{subtitle}</p> : null}
      <div className="mt-3 space-y-2.5">
        {entries.map((item) => {
          const widthPct = Math.max(2, Math.min(100, item.numericPercent));
          return (
            <div key={item.label} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-slate-700">{item.label}</span>
                <span className="font-mono text-slate-600">{item.valueText}</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-slate-800"
                  style={{ width: `${widthPct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
