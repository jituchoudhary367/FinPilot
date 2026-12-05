"use client";

import { RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useHealthStatus } from "@/hooks/use-health-status";
import { env } from "@/lib/env";

export function FoundationStatus(): React.JSX.Element {
  const { apiHealth, readiness, loading, error, refresh } = useHealthStatus();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold tracking-tight">System Connectivity</h2>
          <p className="text-sm text-muted-foreground">
            Backend endpoint: <span className="font-mono">{env.NEXT_PUBLIC_API_BASE_URL}</span>
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void refresh()} disabled={loading}>
          <RefreshCw className={loading ? "h-4 w-4 animate-spin" : "h-4 w-4"} />
          Refresh Status
        </Button>
      </div>

      {error ? (
        <Card className="border-destructive/50">
          <CardHeader>
            <CardTitle className="text-base text-destructive">Backend Unreachable</CardTitle>
            <CardDescription>{error}</CardDescription>
          </CardHeader>
        </Card>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-base">API Health</CardTitle>
            <Badge variant={apiHealth?.status === "ok" ? "default" : "secondary"}>
              {loading ? "Checking" : (apiHealth?.status ?? "Unavailable")}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-1 text-sm text-muted-foreground">
            <p>Endpoint: {env.NEXT_PUBLIC_API_V1_PREFIX}/health</p>
            <p>Service: {apiHealth?.service ?? "—"}</p>
            <p>Version: {apiHealth?.version ?? "—"}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-base">Dependency Readiness</CardTitle>
            <Badge
              variant={
                readiness?.status === "ready"
                  ? "default"
                  : readiness?.status === "not_ready"
                    ? "destructive"
                    : "secondary"
              }
            >
              {loading ? "Checking" : (readiness?.status ?? "Unavailable")}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-muted-foreground">
            <p>Endpoint: /ready</p>
            {readiness ? (
              <ul className="space-y-1">
                {Object.entries(readiness.checks).map(([name, check]) => (
                  <li key={name} className="flex items-center justify-between">
                    <span className="capitalize">{name}</span>
                    <span className="font-mono text-xs">
                      {check.status}
                      {check.latency_ms !== null ? ` (${check.latency_ms} ms)` : ""}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p>Waiting for readiness probe...</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
