import { apiRequest } from "@/lib/api-client";
import type { PaginatedResponse } from "@/types/common";
import type {
  Company,
  EvidenceRecord,
  Portfolio,
  PortfolioHolding,
  Security,
  SourceRecord,
} from "@/types/data";

function wsHeaders(workspaceId: string): Record<string, string> {
  return { "X-Workspace-ID": workspaceId };
}

export async function listCompanies(
  workspaceId: string,
  search?: string
): Promise<PaginatedResponse<Company>> {
  const qs = search ? `?search=${encodeURIComponent(search)}` : "";
  return apiRequest<PaginatedResponse<Company>>(`/companies${qs}`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function listSecurities(workspaceId: string): Promise<PaginatedResponse<Security>> {
  return apiRequest<PaginatedResponse<Security>>("/securities", {
    headers: wsHeaders(workspaceId),
  });
}

export async function listPortfolios(workspaceId: string): Promise<PaginatedResponse<Portfolio>> {
  return apiRequest<PaginatedResponse<Portfolio>>("/portfolios", {
    headers: wsHeaders(workspaceId),
  });
}

export async function listPortfolioHoldings(
  workspaceId: string,
  portfolioId: string
): Promise<PaginatedResponse<PortfolioHolding>> {
  return apiRequest<PaginatedResponse<PortfolioHolding>>(`/portfolios/${portfolioId}/holdings`, {
    headers: wsHeaders(workspaceId),
  });
}

export async function listSources(workspaceId: string): Promise<PaginatedResponse<SourceRecord>> {
  return apiRequest<PaginatedResponse<SourceRecord>>("/sources", {
    headers: wsHeaders(workspaceId),
  });
}

export async function listEvidence(
  workspaceId: string
): Promise<PaginatedResponse<EvidenceRecord>> {
  return apiRequest<PaginatedResponse<EvidenceRecord>>("/evidence", {
    headers: wsHeaders(workspaceId),
  });
}

export async function getEvidenceDetail(
  workspaceId: string,
  evidenceId: string
): Promise<EvidenceRecord> {
  return apiRequest<EvidenceRecord>(`/evidence/${evidenceId}`, {
    headers: wsHeaders(workspaceId),
  });
}
