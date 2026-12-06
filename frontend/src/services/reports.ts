import { apiDownloadBlob, apiRequest, type DownloadedArtifact } from "@/lib/api-client";
import type { PaginatedResponse } from "@/types/common";
import type { ResearchQAReport } from "@/types/quality";
import type {
  FindingEvidenceDetail,
  ReportDetail,
  ReportExportRecord,
  ReportShareRecord,
  ReportSummary,
  ReportVersionSummary,
} from "@/types/reports";

function wsHeaders(workspaceId: string): Record<string, string> {
  return { "X-Workspace-ID": workspaceId };
}

export interface ListReportsParams {
  research_id?: string;
  research_category?: string;
  qa_status?: string;
  search?: string;
  limit?: number;
  offset?: number;
}

export async function listReports(
  workspaceId: string,
  params: ListReportsParams = {}
): Promise<PaginatedResponse<ReportSummary>> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") {
      qs.set(k, String(v));
    }
  });
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiRequest<PaginatedResponse<ReportSummary>>(`/reports${suffix}`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function generateReport(
  workspaceId: string,
  payload: {
    research_id: string;
    title?: string;
    idempotency_key?: string;
    force_new_version?: boolean;
  }
): Promise<ReportDetail> {
  return apiRequest<ReportDetail>("/reports/generate", {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: payload,
    timeoutMs: 25000,
  });
}

export async function getReportDetail(
  workspaceId: string,
  reportId: string,
  version?: number
): Promise<ReportDetail> {
  const suffix = version !== undefined ? `?version=${version}` : "";
  return apiRequest<ReportDetail>(`/reports/${reportId}${suffix}`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function listReportVersions(
  workspaceId: string,
  reportId: string
): Promise<PaginatedResponse<ReportVersionSummary>> {
  return apiRequest<PaginatedResponse<ReportVersionSummary>>(`/reports/${reportId}/versions`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function exportReportArtifact(
  workspaceId: string,
  reportId: string,
  payload: {
    export_format: "pdf" | "markdown" | "csv";
    version_number?: number;
    dataset_key?: string;
    allow_failed_diagnostic?: boolean;
  }
): Promise<DownloadedArtifact> {
  return apiDownloadBlob(`/reports/${reportId}/export`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: payload,
  });
}

export async function listReportExports(
  workspaceId: string,
  reportId: string
): Promise<PaginatedResponse<ReportExportRecord>> {
  return apiRequest<PaginatedResponse<ReportExportRecord>>(`/reports/${reportId}/exports`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function shareReport(
  workspaceId: string,
  reportId: string,
  payload: { shared_with_user_id: string; access_level: "view" | "comment"; note?: string }
): Promise<ReportShareRecord> {
  return apiRequest<ReportShareRecord>(`/reports/${reportId}/share`, {
    method: "POST",
    headers: wsHeaders(workspaceId),
    body: payload,
  });
}

export async function listReportShares(
  workspaceId: string,
  reportId: string
): Promise<PaginatedResponse<ReportShareRecord>> {
  return apiRequest<PaginatedResponse<ReportShareRecord>>(`/reports/${reportId}/shares`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function revokeReportShare(
  workspaceId: string,
  reportId: string,
  shareId: string
): Promise<ReportShareRecord> {
  return apiRequest<ReportShareRecord>(`/reports/${reportId}/share/${shareId}`, {
    method: "DELETE",
    headers: wsHeaders(workspaceId),
  });
}

export async function getReportQA(
  workspaceId: string,
  reportId: string
): Promise<ResearchQAReport> {
  return apiRequest<ResearchQAReport>(`/reports/${reportId}/qa`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function getFindingEvidence(
  workspaceId: string,
  findingId: string
): Promise<FindingEvidenceDetail> {
  return apiRequest<FindingEvidenceDetail>(`/findings/${encodeURIComponent(findingId)}/evidence`, {
    headers: wsHeaders(workspaceId),
  });
}
