export interface KeyFindingItem {
  finding_id: string;
  agent_type: string;
  agent_version: string;
  title: string;
  statement: string;
  finding_type: string;
  claim_type: string;
  confidence: number;
  reporting_period: string | null;
  evidence_refs: string[];
  calculation_refs: string[];
  metric_refs: string[];
  verification_status: string | null;
  rationale: string | null;
  limitations: string[];
}

export interface EvidenceAppendixItem {
  evidence_id: string;
  title: string | null;
  source_name: string | null;
  provider_code: string | null;
  trust_tier: string | null;
  evidence_type: string;
  validation_status: string;
  source_url: string | null;
  publication_date: string | null;
  retrieval_timestamp: string;
  linked_findings: string[];
}

export interface GeneratedReportDocument {
  cover: {
    title: string;
    entity: string | null;
    research_type: string;
    workspace_id: string;
    research_id: string;
    workflow_execution_id: string | null;
    parent_run_id: string | null;
    qa_report_id: string | null;
    qa_status: string | null;
    generation_mode: string;
    is_approved_for_export: boolean;
    generated_at: string;
    reporting_period: string | null;
    agent_versions: Record<string, string>;
  };
  executive_summary: {
    overall_assessment: string;
    classification: string | null;
    major_findings: string[];
    key_strengths: string[];
    key_weaknesses: string[];
    important_risks: string[];
    critical_uncertainties: string[];
    research_completeness: Record<string, unknown>;
    non_advisory_notice: string;
  };
  company_overview: {
    available: boolean;
    company_name: string | null;
    sector: string | null;
    industry: string | null;
    country: string | null;
    exchange: string | null;
    ticker: string | null;
    business_model: Record<string, unknown>;
    securities: Array<Record<string, unknown>>;
    omission_reason: string | null;
  };
  industry_and_market: {
    available: boolean;
    industry_analysis: Record<string, unknown>;
    competitive_landscape: Record<string, unknown>;
    market_positioning: Record<string, unknown>;
    market_developments: Array<Record<string, unknown>>;
    growth_drivers: string[];
    price_series: Array<{
      timestamp: string;
      close_price: string;
      adjusted_close: string | null;
      volume: string | null;
      currency: string;
    }>;
    price_series_currency: string | null;
    omission_reason: string | null;
  };
  financial_statements: {
    available: boolean;
    financial_overview: Record<string, unknown>;
    income_statement_analysis: Record<string, unknown>;
    balance_sheet_analysis: Record<string, unknown>;
    cash_flow_analysis: Record<string, unknown>;
    financial_ratios: Array<Record<string, unknown>>;
    historical_trends: Record<string, unknown>;
    historical_metrics_rows: Array<{
      metric_code: string;
      metric_name: string;
      value: string;
      unit: string;
      currency: string | null;
      reporting_period_type: string;
      period_start: string;
      period_end: string;
      evidence_id: string;
    }>;
    earnings_quality_observations: string[];
    omission_reason: string | null;
  };
  risk_assessment: {
    available: boolean;
    overall_risk_assessment: Record<string, unknown>;
    risk_severity: Record<string, string>;
    risk_register: Array<Record<string, unknown>>;
    risk_mitigations: string[];
    critical_concerns: string[];
    omission_reason: string | null;
  };
  portfolio_analysis: {
    applicable: boolean;
    portfolio_overview: Record<string, unknown>;
    holdings_analysis: Array<Record<string, unknown>>;
    asset_allocation: Record<string, string>;
    sector_exposure: Record<string, string>;
    geographic_exposure: Record<string, string>;
    currency_exposure: Record<string, string>;
    concentration_analysis: Record<string, unknown>;
    historical_performance: Record<string, unknown>;
    diversification_assessment: string | null;
    scenario_analysis: Array<Record<string, unknown>>;
    omission_reason: string | null;
  };
  economic_context: {
    available: boolean;
    economic_overview: Record<string, unknown>;
    economic_indicators: Array<Record<string, unknown>>;
    monetary_policy: Record<string, unknown>;
    fiscal_policy: Record<string, unknown>;
    economic_outlook: Record<string, unknown>;
    industry_implications: string[];
    company_implications: string[];
    omission_reason: string | null;
  };
  investment_committee: {
    available: boolean;
    executive_assessment: string | null;
    investment_thesis: Record<string, unknown>;
    bullish_case: string[];
    bearish_case: string[];
    neutral_case: string[];
    cross_agent_agreements: string[];
    cross_agent_conflicts: string[];
    valuation_context: Record<string, unknown>;
    overall_assessment: Record<string, unknown>;
    omission_reason: string | null;
  };
  key_findings: KeyFindingItem[];
  assumptions_and_limitations: {
    assumptions: string[];
    limitations: string[];
    unresolved_questions: string[];
    missing_data_notices: string[];
    unverified_claim_count: number;
  };
  research_qa: {
    qa_report_id: string | null;
    qa_status: string;
    overall_score: number | null;
    dimension_scores: Record<string, unknown>;
    quality_gate_results: Array<Record<string, unknown>>;
    hard_failures: Array<Record<string, unknown>>;
    warnings: Array<Record<string, unknown>>;
    verified_claims: number;
    unsupported_claims: number;
    contradicted_claims: number;
    unverifiable_claims: number;
    numerical_discrepancies: Array<Record<string, unknown>>;
    missing_evidence: Array<Record<string, unknown>>;
    diagnostic_notice: string | null;
  };
  sources_and_evidence: EvidenceAppendixItem[];
}

export interface ReportVersionSummary {
  id: string;
  report_id: string;
  research_id: string;
  qa_report_id: string | null;
  version_number: number;
  generation_mode: string;
  title: string;
  section_metadata: Record<string, unknown>;
  agent_versions: Record<string, string>;
  evidence_ids: string[];
  calculation_ids: string[];
  content_hash: string;
  created_by: string;
  created_at: string;
}

export interface ReportSummary {
  id: string;
  workspace_id: string;
  research_id: string;
  workflow_execution_id: string | null;
  qa_report_id: string | null;
  parent_report_id: string | null;
  title: string;
  research_category: string;
  entity_label: string | null;
  latest_version: number;
  qa_status_snapshot: string | null;
  is_approved_for_export: boolean;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface ReportDetail extends ReportSummary {
  active_version: ReportVersionSummary;
  document: GeneratedReportDocument;
}

export interface ReportExportRecord {
  id: string;
  workspace_id: string;
  report_id: string;
  report_version: number;
  export_format: "pdf" | "markdown" | "csv";
  dataset_key: string | null;
  status: string;
  file_name: string;
  mime_type: string;
  byte_size: number;
  checksum_sha256: string;
  error_message: string | null;
  exported_by_user_id: string;
  created_at: string;
}

export interface ReportShareRecord {
  id: string;
  workspace_id: string;
  report_id: string;
  shared_with_user_id: string;
  shared_by_user_id: string;
  access_level: "view" | "comment";
  note: string | null;
  is_revoked: boolean;
  revoked_by_user_id: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface FindingEvidenceDetail {
  finding: KeyFindingItem;
  evidence_items: EvidenceAppendixItem[];
  calculation_ids: string[];
}
