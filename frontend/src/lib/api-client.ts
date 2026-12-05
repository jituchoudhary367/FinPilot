import { env } from "@/lib/env";

export interface ApiErrorPayload {
  error: {
    code: string;
    message: string;
    details?: Array<{
      field: string | null;
      message: string;
      type: string;
    }>;
  };
  request_id?: string | null;
}

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;

  constructor(
    message: string,
    options: { status: number; code?: string; requestId?: string | null }
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = options.status;
    this.code = options.code ?? "api_error";
    this.requestId = options.requestId ?? null;
  }
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  timeoutMs?: number;
  useApiV1Prefix?: boolean;
  acceptedStatuses?: number[];
}

const DEFAULT_TIMEOUT_MS = 5000;

export function buildApiUrl(path: string, useApiV1Prefix = true): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const prefix = useApiV1Prefix ? env.NEXT_PUBLIC_API_V1_PREFIX : "";
  return `${env.NEXT_PUBLIC_API_BASE_URL}${prefix}${normalizedPath}`;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    body,
    timeoutMs = DEFAULT_TIMEOUT_MS,
    useApiV1Prefix = true,
    acceptedStatuses = [],
    headers,
    ...fetchOptions
  } = options;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(buildApiUrl(path, useApiV1Prefix), {
      ...fetchOptions,
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

    const contentType = response.headers.get("content-type") ?? "";
    const isJson = contentType.includes("application/json");
    const payload: unknown = isJson ? await response.json() : await response.text();
    const isAccepted = response.ok || acceptedStatuses.includes(response.status);

    if (!isAccepted) {
      const apiPayload =
        typeof payload === "object" && payload !== null && "error" in payload
          ? (payload as ApiErrorPayload)
          : null;

      throw new ApiClientError(
        apiPayload?.error.message ?? `Request failed with status ${response.status}`,
        {
          status: response.status,
          code: apiPayload?.error.code ?? `http_${response.status}`,
          requestId: apiPayload?.request_id ?? response.headers.get("x-request-id"),
        }
      );
    }

    return payload as T;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiClientError("Request timed out", { status: 408, code: "request_timeout" });
    }
    throw new ApiClientError(
      error instanceof Error ? error.message : "Network error while contacting backend API",
      { status: 0, code: "network_error" }
    );
  } finally {
    clearTimeout(timeoutId);
  }
}
