import { apiRequest } from "@/lib/api-client";
import type { PaginatedResponse } from "@/types/common";

export interface MCPServer {
  id: string;
  workspace_id: string;
  name: string;
  provider_code: string;
  description: string;
  server_type: string;
  transport_type: string;
  provider_category: string;
  trust_tier: string;
  is_enabled: boolean;
  status: string;
  health_status: string;
  circuit_state: string;
  failure_count: number;
  rate_limit_per_minute: number;
  cache_ttl_seconds: number;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface MCPTool {
  id: string;
  workspace_id: string;
  server_id: string;
  tool_name: string;
  provider_code: string;
  description: string | null;
  permission_classification: string;
  data_category: string;
  access_mode: string;
  approval_status: string;
  is_enabled: boolean;
  is_available: boolean;
  schema_fingerprint: string;
  discovered_at: string;
  approved_at: string | null;
}

export interface MCPExecutionRecord {
  id: string;
  agent_identity: string;
  server_id: string;
  tool_id: string;
  provider_code: string;
  execution_status: string;
  validation_status: string;
  cache_status: string;
  retry_count: number;
  duration_ms: number;
  error_category: string | null;
  error_message: string | null;
  requested_at: string;
}

export interface MCPProviderMatrixEntry {
  provider_code: string;
  display_name: string;
  provider_category: string;
  trust_tier: string;
  server_type: string;
  transport_type: string;
  status: string;
  official_mcp_available: boolean;
  notes: string;
}

export interface MCPTelemetrySummary {
  workspace_id: string;
  total_executions: number;
  success_count: number;
  failed_count: number;
  timeout_count: number;
  rate_limited_count: number;
  circuit_open_count: number;
  cache_hits: number;
  cache_misses: number;
  cache_hit_ratio: number;
  avg_duration_ms: number;
  p95_duration_ms: number;
  provider_matrix: MCPProviderMatrixEntry[];
}

function wsHeaders(workspaceId: string): Record<string, string> {
  return { "X-Workspace-ID": workspaceId };
}

export function listMCPServers(workspaceId: string): Promise<PaginatedResponse<MCPServer>> {
  return apiRequest<PaginatedResponse<MCPServer>>("/mcp/servers", {
    headers: wsHeaders(workspaceId),
  });
}

export function connectMCPServer(workspaceId: string, serverId: string): Promise<MCPServer> {
  return apiRequest<MCPServer>(`/mcp/servers/${serverId}/connect`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
  });
}

export function disconnectMCPServer(workspaceId: string, serverId: string): Promise<MCPServer> {
  return apiRequest<MCPServer>(`/mcp/servers/${serverId}/disconnect`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
  });
}

export function discoverMCPServerTools(
  workspaceId: string,
  serverId: string
): Promise<{ discovered_count: number; schema_changed_count: number }> {
  return apiRequest(`/mcp/servers/${serverId}/discover`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
  });
}

export function listMCPTools(workspaceId: string): Promise<PaginatedResponse<MCPTool>> {
  return apiRequest<PaginatedResponse<MCPTool>>("/mcp/tools", {
    headers: wsHeaders(workspaceId),
  });
}

export function approveMCPTool(workspaceId: string, toolId: string): Promise<MCPTool> {
  return apiRequest<MCPTool>(`/mcp/tools/${toolId}/approve`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: { reason: "Approved by workspace administrator via MCP Governance UI" },
  });
}

export function disableMCPTool(workspaceId: string, toolId: string): Promise<MCPTool> {
  return apiRequest<MCPTool>(`/mcp/tools/${toolId}/disable`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: { approval_status: "disabled", reason: "Disabled via MCP Governance UI" },
  });
}

export function listMCPExecutions(
  workspaceId: string
): Promise<PaginatedResponse<MCPExecutionRecord>> {
  return apiRequest<PaginatedResponse<MCPExecutionRecord>>("/mcp/executions?limit=25", {
    headers: wsHeaders(workspaceId),
  });
}

export function getMCPTelemetry(workspaceId: string): Promise<MCPTelemetrySummary> {
  return apiRequest<MCPTelemetrySummary>("/mcp/telemetry", {
    headers: wsHeaders(workspaceId),
  });
}
