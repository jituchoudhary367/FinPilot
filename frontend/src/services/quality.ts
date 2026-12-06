import { apiRequest } from "@/lib/api-client";
import type { PaginatedResponse } from "@/types/common";
import type {
  EvaluationDataset,
  EvaluationRun,
  GuardrailPolicy,
  GuardrailViolation,
  QualityFeedbackCreatePayload,
  QualityFeedbackRecord,
  QualityMetrics,
  RegressionComparison,
  ResearchQAReport,
} from "@/types/quality";

function wsHeaders(workspaceId: string): Record<string, string> {
  return { "X-Workspace-ID": workspaceId };
}

export async function getQualityMetrics(workspaceId: string): Promise<QualityMetrics> {
  return apiRequest<QualityMetrics>("/quality/metrics", {
    headers: wsHeaders(workspaceId),
  });
}

export async function getResearchQA(
  workspaceId: string,
  researchId: string
): Promise<ResearchQAReport> {
  return apiRequest<ResearchQAReport>(`/research/${researchId}/qa`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function rerunResearchQA(
  workspaceId: string,
  researchId: string,
  rerunReason?: string
): Promise<ResearchQAReport> {
  return apiRequest<ResearchQAReport>(`/research/${researchId}/qa/run`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: { rerun_reason: rerunReason ?? "Manual analyst verification rerun" },
  });
}

export async function listGuardrailPolicies(
  workspaceId: string
): Promise<PaginatedResponse<GuardrailPolicy>> {
  return apiRequest<PaginatedResponse<GuardrailPolicy>>("/guardrails/policies", {
    headers: wsHeaders(workspaceId),
  });
}

export async function listGuardrailViolations(
  workspaceId: string
): Promise<PaginatedResponse<GuardrailViolation>> {
  return apiRequest<PaginatedResponse<GuardrailViolation>>("/guardrails/violations", {
    headers: wsHeaders(workspaceId),
  });
}

export async function listEvaluationDatasets(
  workspaceId: string
): Promise<PaginatedResponse<EvaluationDataset>> {
  return apiRequest<PaginatedResponse<EvaluationDataset>>("/evaluations/datasets", {
    headers: wsHeaders(workspaceId),
  });
}

export async function listEvaluationRuns(
  workspaceId: string
): Promise<PaginatedResponse<EvaluationRun>> {
  return apiRequest<PaginatedResponse<EvaluationRun>>("/evaluations/runs", {
    headers: wsHeaders(workspaceId),
  });
}

export async function runEvaluationSuite(
  workspaceId: string,
  payload: { dataset_key?: string; agent_type?: string }
): Promise<EvaluationRun> {
  return apiRequest<EvaluationRun>("/evaluations/runs", {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: payload,
    timeoutMs: 25000,
  });
}

export async function listRegressionComparisons(
  workspaceId: string
): Promise<PaginatedResponse<RegressionComparison>> {
  return apiRequest<PaginatedResponse<RegressionComparison>>("/evaluations/regressions", {
    headers: wsHeaders(workspaceId),
  });
}

export async function submitFeedback(
  workspaceId: string,
  payload: QualityFeedbackCreatePayload
): Promise<QualityFeedbackRecord> {
  return apiRequest<QualityFeedbackRecord>("/feedback", {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: payload,
  });
}

export async function listResearchFeedback(
  workspaceId: string,
  researchId: string
): Promise<PaginatedResponse<QualityFeedbackRecord>> {
  return apiRequest<PaginatedResponse<QualityFeedbackRecord>>(`/research/${researchId}/feedback`, {
    headers: wsHeaders(workspaceId),
  });
}
