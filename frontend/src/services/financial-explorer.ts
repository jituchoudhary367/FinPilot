import { apiRequest } from "@/lib/api-client";
import type { PaginatedResponse } from "@/types/common";

export interface FinancialStatementRow {
  id: string;
  company_id: string;
  statement_type: string;
  fiscal_year: number;
  fiscal_period: string;
  period_end_date: string;
  currency: string;
  unit: string;
  revenue: string | null;
  gross_profit: string | null;
  operating_income: string | null;
  net_income: string | null;
  total_assets: string | null;
  total_liabilities: string | null;
  total_equity: string | null;
  operating_cash_flow: string | null;
  free_cash_flow: string | null;
  validation_status?: string;
}

export interface FinancialMetricRow {
  id: string;
  company_id: string;
  metric_code: string;
  metric_name: string;
  fiscal_year: number;
  fiscal_period: string;
  value: string;
  unit: string;
  currency: string | null;
  is_calculated?: boolean;
}

export interface MarketDataRow {
  id: string;
  security_id: string;
  symbol?: string;
  observation_date: string;
  open_price: string | null;
  high_price: string | null;
  low_price: string | null;
  close_price: string | null;
  volume: number | null;
  currency: string;
}

export interface EconomicIndicatorRow {
  id: string;
  indicator_code: string;
  indicator_name: string;
  geography: string;
  observation_date: string;
  value: string;
  unit: string;
  frequency: string;
}

function wsHeaders(workspaceId: string): Record<string, string> {
  return { "X-Workspace-ID": workspaceId };
}

export function listFinancialStatements(
  workspaceId: string
): Promise<PaginatedResponse<FinancialStatementRow>> {
  return apiRequest<PaginatedResponse<FinancialStatementRow>>("/financial-statements?limit=50", {
    headers: wsHeaders(workspaceId),
  });
}

export function listFinancialMetrics(
  workspaceId: string
): Promise<PaginatedResponse<FinancialMetricRow>> {
  return apiRequest<PaginatedResponse<FinancialMetricRow>>("/financial-metrics?limit=100", {
    headers: wsHeaders(workspaceId),
  });
}

export function listMarketData(workspaceId: string): Promise<PaginatedResponse<MarketDataRow>> {
  return apiRequest<PaginatedResponse<MarketDataRow>>("/market-data?limit=50", {
    headers: wsHeaders(workspaceId),
  });
}

export function listEconomicIndicators(
  workspaceId: string
): Promise<PaginatedResponse<EconomicIndicatorRow>> {
  return apiRequest<PaginatedResponse<EconomicIndicatorRow>>("/economic-indicators?limit=50", {
    headers: wsHeaders(workspaceId),
  });
}
