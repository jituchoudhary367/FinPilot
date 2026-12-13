import { apiRequest } from "@/lib/api-client";

export interface WorkspaceOperationsUsage {
  workspace_id: string;
  window_hours: number;
  tokens_used_24h: number;
  tokens_used_total: number;
  daily_token_budget: number;
  budget_utilization_pct: number;
  mcp_calls_24h: number;
  export_storage_bytes: number;
  active_research_runs: number;
  workspace_concurrency_limit: number;
}

export function getWorkspaceOperationsUsage(
  workspaceId: string
): Promise<WorkspaceOperationsUsage> {
  return apiRequest<WorkspaceOperationsUsage>("/operations/usage", {
    headers: { "X-Workspace-ID": workspaceId },
  });
}
