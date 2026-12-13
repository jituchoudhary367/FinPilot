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
  readonly traceId: string | null;
  readonly retryAfterSeconds: number | null;

  constructor(
    message: string,
    options: {
      status: number;
      code?: string;
      requestId?: string | null;
      traceId?: string | null;
      retryAfterSeconds?: number | null;
    }
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = options.status;
    this.code = options.code ?? "api_error";
    this.requestId = options.requestId ?? null;
    this.traceId = options.traceId ?? null;
    this.retryAfterSeconds = options.retryAfterSeconds ?? null;
  }
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  timeoutMs?: number;
  useApiV1Prefix?: boolean;
  acceptedStatuses?: number[];
  retryOnUnauthorized?: boolean;
}

const DEFAULT_TIMEOUT_MS = 8000;
const CSRF_COOKIE_NAME = "finpilot_csrf_token";
const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

let inMemoryCsrfToken: string | null = null;
let refreshPromise: Promise<boolean> | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setInMemoryCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function registerUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function readCsrfCookie(): string | null {
  if (typeof document !== "undefined") {
    const cookies = document.cookie.split(";");
    for (const entry of cookies) {
      const [rawKey, ...rawValueParts] = entry.trim().split("=");
      if (rawKey === CSRF_COOKIE_NAME) {
        return decodeURIComponent(rawValueParts.join("="));
      }
    }
  }
  return inMemoryCsrfToken;
}

export function buildApiUrl(path: string, useApiV1Prefix = true): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const prefix = useApiV1Prefix ? env.NEXT_PUBLIC_API_V1_PREFIX : "";
  return `${env.NEXT_PUBLIC_API_BASE_URL}${prefix}${normalizedPath}`;
}

async function attemptSessionRefresh(): Promise<boolean> {
  if (refreshPromise) {
    return refreshPromise;
  }

  refreshPromise = (async () => {
    try {
      const csrf = readCsrfCookie();
      const response = await fetch(buildApiUrl("/auth/refresh", true), {
        method: "POST",
        credentials: "include",
        headers: {
          Accept: "application/json",
          ...(csrf ? { "X-CSRF-Token": csrf } : {}),
        },
      });
      if (!response.ok) {
        return false;
      }
      const data = (await response.json()) as { csrf_token?: string };
      if (data.csrf_token) {
        inMemoryCsrfToken = data.csrf_token;
      }
      return true;
    } catch {
      return false;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    body,
    timeoutMs = DEFAULT_TIMEOUT_MS,
    useApiV1Prefix = true,
    acceptedStatuses = [],
    retryOnUnauthorized = true,
    headers,
    method = "GET",
    ...fetchOptions
  } = options;

  const upperMethod = method.toUpperCase();
  const csrfToken = MUTATING_METHODS.has(upperMethod) ? readCsrfCookie() : null;

  const controller = new AbortController();
  const externalSignal = fetchOptions.signal;
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(buildApiUrl(path, useApiV1Prefix), {
      ...fetchOptions,
      method: upperMethod,
      credentials: "include",
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

    if (
      response.status === 401 &&
      retryOnUnauthorized &&
      !path.startsWith("/auth/login") &&
      !path.startsWith("/auth/register") &&
      !path.startsWith("/auth/refresh")
    ) {
      const refreshed = await attemptSessionRefresh();
      if (refreshed) {
        return apiRequest<T>(path, { ...options, retryOnUnauthorized: false });
      }
      unauthorizedHandler?.();
    }

    const contentType = response.headers.get("content-type") ?? "";
    const isJson = contentType.includes("application/json");
    const payload: unknown = isJson ? await response.json() : await response.text();
    const isAccepted = response.ok || acceptedStatuses.includes(response.status);

    if (!isAccepted) {
      const apiPayload =
        typeof payload === "object" && payload !== null && "error" in payload
          ? (payload as ApiErrorPayload)
          : null;
      const retryHeader = response.headers.get("retry-after");
      const retryAfterSeconds =
        retryHeader && /^\d+$/.test(retryHeader.trim()) ? Number(retryHeader.trim()) : null;

      throw new ApiClientError(
        apiPayload?.error.message ?? `Request failed with status ${response.status}`,
        {
          status: response.status,
          code: apiPayload?.error.code ?? `http_${response.status}`,
          requestId: apiPayload?.request_id ?? response.headers.get("x-request-id"),
          traceId: response.headers.get("x-trace-id"),
          retryAfterSeconds,
        }
      );
    }

    return payload as T;
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiClientError("Request timed out or cancelled", {
        status: 408,
        code: "request_timeout",
      });
    }
    throw new ApiClientError(
      error instanceof Error ? error.message : "Network error while contacting backend API",
      { status: 0, code: "network_error" }
    );
  } finally {
    clearTimeout(timeoutId);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }
}

export interface DownloadedArtifact {
  blob: Blob;
  filename: string | null;
  mimeType: string;
  exportId: string | null;
  checksumSha256: string | null;
}

export async function apiDownloadBlob(
  path: string,
  options: RequestOptions = {}
): Promise<DownloadedArtifact> {
  const {
    body,
    timeoutMs = 20000,
    useApiV1Prefix = true,
    retryOnUnauthorized = true,
    headers,
    method = "POST",
    ...fetchOptions
  } = options;

  const upperMethod = method.toUpperCase();
  const csrfToken = MUTATING_METHODS.has(upperMethod) ? readCsrfCookie() : null;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(buildApiUrl(path, useApiV1Prefix), {
      ...fetchOptions,
      method: upperMethod,
      credentials: "include",
      signal: controller.signal,
      headers: {
        Accept: "*/*",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(csrfToken ? { "X-CSRF-Token": csrfToken } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

    if (response.status === 401 && retryOnUnauthorized) {
      const refreshed = await attemptSessionRefresh();
      if (refreshed) {
        return apiDownloadBlob(path, { ...options, retryOnUnauthorized: false });
      }
      unauthorizedHandler?.();
    }

    if (!response.ok) {
      const contentType = response.headers.get("content-type") ?? "";
      const payload: unknown = contentType.includes("application/json")
        ? await response.json()
        : await response.text();
      const apiPayload =
        typeof payload === "object" && payload !== null && "error" in payload
          ? (payload as ApiErrorPayload)
          : null;
      throw new ApiClientError(
        apiPayload?.error.message ?? `Export failed with status ${response.status}`,
        {
          status: response.status,
          code: apiPayload?.error.code ?? `http_${response.status}`,
          requestId: apiPayload?.request_id ?? response.headers.get("x-request-id"),
        }
      );
    }

    const disposition = response.headers.get("content-disposition") ?? "";
    const match = /filename="?([^"]+)"?/i.exec(disposition);
    return {
      blob: await response.blob(),
      filename: match?.[1] ?? null,
      mimeType: response.headers.get("content-type") ?? "application/octet-stream",
      exportId: response.headers.get("x-export-id"),
      checksumSha256: response.headers.get("x-export-checksum-sha256"),
    };
  } catch (error) {
    if (error instanceof ApiClientError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiClientError("Export request timed out", {
        status: 408,
        code: "request_timeout",
      });
    }
    throw new ApiClientError(
      error instanceof Error ? error.message : "Network error during file download",
      { status: 0, code: "network_error" }
    );
  } finally {
    clearTimeout(timeoutId);
  }
}
