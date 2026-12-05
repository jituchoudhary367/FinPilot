import { apiRequest } from "@/lib/api-client";
import type { HealthResponse, ReadinessResponse } from "@/types/health";

export function fetchApiHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", {
    method: "GET",
    useApiV1Prefix: true,
    cache: "no-store",
  });
}

export function fetchProcessReadiness(): Promise<ReadinessResponse> {
  return apiRequest<ReadinessResponse>("/ready", {
    method: "GET",
    useApiV1Prefix: false,
    acceptedStatuses: [503],
    cache: "no-store",
  });
}
