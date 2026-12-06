import { apiRequest } from "@/lib/api-client";
import type { PaginatedResponse } from "@/types/common";
import type {
  AgentRegistration,
  ResearchRun,
  ResearchRunCreatePayload,
  ResearchRunRerunPayload,
  ResearchRunUpdatePayload,
  ResearchStatusSummary,
  WorkflowDetailResponse,
} from "@/types/research";

function wsHeaders(workspaceId: string): Record<string, string> {
  return { "X-Workspace-ID": workspaceId };
}

export interface ListResearchParams {
  status?: string;
  research_category?: string;
  qa_status?: string;
  entity_id?: string;
  search?: string;
  include_archived?: boolean;
  date_from?: string;
  date_to?: string;
  limit?: number;
  offset?: number;
}

export async function listResearchRuns(
  workspaceId: string,
  params: ListResearchParams = {}
): Promise<PaginatedResponse<ResearchRun>> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") {
      qs.set(k, String(v));
    }
  });
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<PaginatedResponse<ResearchRun>>(`/research${suffix}`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function createResearchRun(
  workspaceId: string,
  payload: ResearchRunCreatePayload
): Promise<WorkflowDetailResponse> {
  return apiRequest<WorkflowDetailResponse>("/research", {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: payload,
    timeoutMs: 30000,
  });
}

export async function getResearchRunDetail(
  workspaceId: string,
  runId: string
): Promise<WorkflowDetailResponse> {
  return apiRequest<WorkflowDetailResponse>(`/research/${runId}`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function getResearchStatusSummary(
  workspaceId: string,
  runId: string
): Promise<ResearchStatusSummary> {
  return apiRequest<ResearchStatusSummary>(`/research/${runId}/status`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function updateResearchRun(
  workspaceId: string,
  runId: string,
  payload: ResearchRunUpdatePayload
): Promise<ResearchRun> {
  return apiRequest<ResearchRun>(`/research/${runId}`, {
    method: "PATCH",
    headers: wsHeaders(workspaceId),
    body: payload,
  });
}

export async function cancelResearchRun(
  workspaceId: string,
  runId: string
): Promise<WorkflowDetailResponse> {
  return apiRequest<WorkflowDetailResponse>(`/research/${runId}/cancel`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
  });
}

export async function retryResearchRun(
  workspaceId: string,
  runId: string
): Promise<WorkflowDetailResponse> {
  return apiRequest<WorkflowDetailResponse>(`/research/${runId}/retry`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
    timeoutMs: 30000,
  });
}

export async function rerunResearchRun(
  workspaceId: string,
  runId: string,
  payload: ResearchRunRerunPayload
): Promise<WorkflowDetailResponse> {
  return apiRequest<WorkflowDetailResponse>(`/research/${runId}/rerun`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: payload,
    timeoutMs: 30000,
  });
}

export async function listAgents(
  workspaceId: string
): Promise<PaginatedResponse<AgentRegistration>> {
  return apiRequest<PaginatedResponse<AgentRegistration>>("/agents", {
    headers: wsHeaders(workspaceId),
  });
}
