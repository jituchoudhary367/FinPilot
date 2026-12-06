import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import ReportDetailPage from "@/app/reports/[reportId]/page";
import * as authProvider from "@/components/auth/auth-provider";
import * as qualityService from "@/services/quality";
import * as reportsService from "@/services/reports";
import * as workspaceService from "@/services/workspaces";
import type { ReportDetail } from "@/types/reports";

const pushMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock, replace: vi.fn() }),
  usePathname: () => "/reports/rep-1",
  useParams: () => ({ reportId: "rep-1" }),
}));

const WORKSPACE = {
  id: "ws-1",
  name: "Institutional Alpha",
  slug: "institutional-alpha",
  description: null,
  owner_id: "user-1",
  status: "active",
  current_user_role: "owner" as const,
  permissions: ["report:read", "report:export", "report:share"],
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const USER = {
  id: "user-1",
  full_name: "Ada Lovelace",
  email: "ada@finpilot.local",
  status: "active",
  email_verified: true,
  created_at: "2026-12-01T00:00:00Z",
  last_login_at: null,
};

function makeReport(overrides: { qaStatus: string; approved: boolean }): ReportDetail {
  return {
    id: "rep-1",
    workspace_id: "ws-1",
    research_id: "run-1",
    workflow_execution_id: "wf-1",
    qa_report_id: "qa-1",
    parent_report_id: null,
    title: "Acme FY2025 Report",
    research_category: "company_research",
    entity_label: "Acme Technologies",
    latest_version: 1,
    qa_status_snapshot: overrides.qaStatus,
    is_approved_for_export: overrides.approved,
    created_by: "user-1",
    created_at: "2026-12-06T09:05:00Z",
    updated_at: "2026-12-06T09:05:00Z",
    active_version: {
      id: "ver-1",
      report_id: "rep-1",
      research_id: "run-1",
      qa_report_id: "qa-1",
      version_number: 1,
      generation_mode: overrides.approved ? "standard" : "diagnostic_draft",
      title: "Acme FY2025 Report",
      section_metadata: {},
      agent_versions: { financial_statement: "1.0.0" },
      evidence_ids: ["ev-1"],
      calculation_ids: ["calc-1"],
      content_hash: "deadbeef1234",
      created_by: "user-1",
      created_at: "2026-12-06T09:05:00Z",
    },
    document: {
      cover: {
        title: "Acme FY2025 Report",
        entity: "Acme Technologies",
        research_type: "company_research",
        workspace_id: "ws-1",
        research_id: "run-1",
        workflow_execution_id: "wf-1",
        parent_run_id: null,
        qa_report_id: "qa-1",
        qa_status: overrides.qaStatus,
        generation_mode: overrides.approved ? "standard" : "diagnostic_draft",
        is_approved_for_export: overrides.approved,
        generated_at: "2026-12-06T09:05:00Z",
        reporting_period: "FY2025",
        agent_versions: { financial_statement: "1.0.0" },
      },
      executive_summary: {
        overall_assessment: "Gross margins expanded 120 bps YoY.",
        classification: "Balanced",
        major_findings: [],
        key_strengths: ["Recurring revenue resilience"],
        key_weaknesses: [],
        important_risks: [],
        critical_uncertainties: [],
        research_completeness: {},
        non_advisory_notice:
          "Decision-support research report only; not personalized investment advice.",
      },
      company_overview: {
        available: true,
        company_name: "Acme Technologies",
        sector: "TECH",
        industry: "SOFTWARE",
        country: "US",
        exchange: "NASDAQ",
        ticker: "ACME",
        business_model: {},
        securities: [],
        omission_reason: null,
      },
      industry_and_market: {
        available: true,
        industry_analysis: {},
        competitive_landscape: {},
        market_positioning: {},
        market_developments: [],
        growth_drivers: ["Enterprise AI adoption"],
        price_series: [
          {
            timestamp: "2026-12-01T00:00:00Z",
            close_price: "112.00",
            adjusted_close: null,
            volume: "1000",
            currency: "USD",
          },
        ],
        price_series_currency: "USD",
        omission_reason: null,
      },
      financial_statements: {
        available: true,
        financial_overview: {},
        income_statement_analysis: {},
        balance_sheet_analysis: {},
        cash_flow_analysis: {},
        financial_ratios: [
          {
            metric_name: "Gross Margin",
            value: "0.72",
            unit: "ratio",
            currency: "USD",
            formula: "gp / rev",
          },
        ],
        historical_trends: {},
        historical_metrics_rows: [],
        earnings_quality_observations: [],
        omission_reason: null,
      },
      risk_assessment: {
        available: false,
        overall_risk_assessment: {},
        risk_severity: {},
        risk_register: [],
        risk_mitigations: [],
        critical_concerns: [],
        omission_reason: "Omitted",
      },
      portfolio_analysis: {
        applicable: false,
        portfolio_overview: {},
        holdings_analysis: [],
        asset_allocation: {},
        sector_exposure: {},
        geographic_exposure: {},
        currency_exposure: {},
        concentration_analysis: {},
        historical_performance: {},
        diversification_assessment: null,
        scenario_analysis: [],
        omission_reason: "No target portfolio",
      },
      economic_context: {
        available: false,
        economic_overview: {},
        economic_indicators: [],
        monetary_policy: {},
        fiscal_policy: {},
        economic_outlook: {},
        industry_implications: [],
        company_implications: [],
        omission_reason: "Omitted",
      },
      investment_committee: {
        available: false,
        executive_assessment: null,
        investment_thesis: {},
        bullish_case: [],
        bearish_case: [],
        neutral_case: [],
        cross_agent_agreements: [],
        cross_agent_conflicts: [],
        valuation_context: {},
        overall_assessment: {},
        omission_reason: "Omitted",
      },
      key_findings: [
        {
          finding_id: "fin-gpm-1",
          agent_type: "financial_statement",
          agent_version: "1.0.0",
          title: "Gross Margin Expansion",
          statement: "FY2025 gross margin reached 72% backed by Phase 5 calculations.",
          finding_type: "metric_observation",
          claim_type: "calculated_metric",
          confidence: 0.94,
          reporting_period: "FY2025",
          evidence_refs: ["ev-1"],
          calculation_refs: ["calc-1"],
          metric_refs: [],
          verification_status: "verified",
          rationale: null,
          limitations: [],
        },
      ],
      assumptions_and_limitations: {
        assumptions: [],
        limitations: ["Single fiscal year sample"],
        unresolved_questions: [],
        missing_data_notices: [],
        unverified_claim_count: 0,
      },
      research_qa: {
        qa_report_id: "qa-1",
        qa_status: overrides.qaStatus,
        overall_score: overrides.approved ? 0.95 : 0.4,
        dimension_scores: {},
        quality_gate_results: [{ gate_name: "evidence_grounding", passed: overrides.approved }],
        hard_failures: [],
        warnings: [],
        verified_claims: 1,
        unsupported_claims: 0,
        contradicted_claims: overrides.approved ? 0 : 1,
        unverifiable_claims: 0,
        numerical_discrepancies: [],
        missing_evidence: [],
        diagnostic_notice: overrides.approved
          ? null
          : "Blocking QA gate failed due to contradicted claim.",
      },
      sources_and_evidence: [
        {
          evidence_id: "ev-1",
          title: "Acme FY2025 10-K",
          source_name: "SEC EDGAR",
          provider_code: "SEC",
          trust_tier: "tier_1",
          evidence_type: "regulatory_filing",
          validation_status: "validated",
          source_url: null,
          publication_date: "2026-02-15",
          retrieval_timestamp: "2026-12-01T10:00:00Z",
          linked_findings: ["fin-gpm-1"],
        },
      ],
    },
  };
}

describe("Interactive Report Viewer, Finding Evidence, Export, Sharing & Feedback", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(authProvider, "useAuth").mockReturnValue({
      user: USER,
      workspaces: [WORKSPACE],
      activeWorkspace: WORKSPACE,
      loading: false,
      sessionExpired: false,
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
      refreshSessionData: vi.fn(),
      selectWorkspace: vi.fn(),
      clearSessionExpired: vi.fn(),
    });
    vi.spyOn(reportsService, "listReportVersions").mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(reportsService, "listReportExports").mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(reportsService, "listReportShares").mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(workspaceService, "listWorkspaceMembers").mockResolvedValue([
      {
        id: "mem-2",
        workspace_id: "ws-1",
        user_id: "user-2",
        full_name: "Grace Hopper",
        email: "grace@finpilot.local",
        role: "member",
        status: "active",
        joined_at: "2026-12-01T00:00:00Z",
      },
    ]);
  });

  it("opens finding evidence drawer, shares within workspace, and submits feedback", async () => {
    vi.spyOn(reportsService, "getReportDetail").mockResolvedValue(
      makeReport({ qaStatus: "passed", approved: true })
    );
    vi.spyOn(reportsService, "getFindingEvidence").mockResolvedValue({
      finding: makeReport({ qaStatus: "passed", approved: true }).document.key_findings[0]!,
      evidence_items: makeReport({ qaStatus: "passed", approved: true }).document
        .sources_and_evidence,
      calculation_ids: ["calc-1"],
    });
    const shareSpy = vi.spyOn(reportsService, "shareReport").mockResolvedValue({
      id: "sh-1",
      workspace_id: "ws-1",
      report_id: "rep-1",
      shared_with_user_id: "user-2",
      shared_by_user_id: "user-1",
      access_level: "view",
      note: null,
      is_revoked: false,
      revoked_by_user_id: null,
      revoked_at: null,
      created_at: "2026-12-06T09:10:00Z",
    });
    const fbSpy = vi.spyOn(qualityService, "submitFeedback").mockResolvedValue({
      id: "fb-1",
      workspace_id: "ws-1",
      research_id: "run-1",
      report_id: "rep-1",
      agent_output_id: null,
      agent_type: null,
      claim_id: null,
      feedback_category: "missing_research_area",
      severity: "medium",
      comment: "Add margin bridge comparison",
      suggested_correction: null,
      review_status: "submitted",
      submitted_by_user_id: "user-1",
      created_at: "2026-12-06T09:12:00Z",
    });

    render(<ReportDetailPage />);
    await waitFor(() => {
      expect(screen.getByText("Gross Margin Expansion")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Inspect Evidence/i }));
    await waitFor(() => {
      expect(screen.getByText(/Evidence Drawer: Gross Margin Expansion/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Calculation IDs: calc-1/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Share with Member/i }));
    await waitFor(() => {
      expect(shareSpy).toHaveBeenCalledTimes(1);
    });

    fireEvent.change(screen.getByLabelText(/Feedback Details/i), {
      target: { value: "Add margin bridge comparison" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Record Feedback/i }));
    await waitFor(() => {
      expect(fbSpy).toHaveBeenCalledTimes(1);
    });
  });

  it("displays FAILED QA diagnostic draft warning and blocks exports until acknowledged", async () => {
    vi.spyOn(reportsService, "getReportDetail").mockResolvedValue(
      makeReport({ qaStatus: "failed", approved: false })
    );

    render(<ReportDetailPage />);
    await waitFor(() => {
      expect(
        screen.getByText(/DIAGNOSTIC DRAFT ONLY — QA QUALITY GATES FAILED/i)
      ).toBeInTheDocument();
    });

    const pdfBtn = screen.getByRole("button", { name: /^PDF$/i });
    expect(pdfBtn).toBeDisabled();

    fireEvent.click(screen.getByLabelText(/Acknowledge Failed QA Diagnostic Draft export/i));
    expect(pdfBtn).toBeEnabled();
  });
});
