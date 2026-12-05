export type DependencyStatus = "up" | "down";

export interface DependencyCheck {
  status: DependencyStatus;
  latency_ms: number | null;
  detail: string | null;
}

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface ReadinessResponse {
  status: "ready" | "not_ready";
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  checks: Record<string, DependencyCheck>;
}
