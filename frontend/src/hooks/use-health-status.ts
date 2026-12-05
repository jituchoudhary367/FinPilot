"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiClientError } from "@/lib/api-client";
import { fetchApiHealth, fetchProcessReadiness } from "@/services/health";
import type { HealthResponse, ReadinessResponse } from "@/types/health";

export interface HealthState {
  apiHealth: HealthResponse | null;
  readiness: ReadinessResponse | null;
  loading: boolean;
  error: string | null;
  refresh: () => Promise<void>;
}

export function useHealthStatus(): HealthState {
  const [apiHealth, setApiHealth] = useState<HealthResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const [healthResult, readinessResult] = await Promise.all([
        fetchApiHealth(),
        fetchProcessReadiness(),
      ]);
      setApiHealth(healthResult);
      setReadiness(readinessResult);
    } catch (err) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : "Unable to reach the FinPilot backend service";
      setError(message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { apiHealth, readiness, loading, error, refresh };
}
