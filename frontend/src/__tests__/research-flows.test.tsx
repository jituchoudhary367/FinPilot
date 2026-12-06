import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import OverviewPage from "@/app/overview/page";
import NewResearchPage from "@/app/research/new/page";
import ResearchDetailPage from "@/app/research/[runId]/page";
import * as authProvider from "@/components/auth/auth-provider";
import * as dataService from "@/services/data";
import * as qualityService from "@/services/quality";
import * as reportsService from "@/services/reports";
import * as researchService from "@/services/research";

const pushMock = vi.fn();
const replaceMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock, replace: replaceMock }),
  usePathname: () => "/overview",
  useParams: () => ({ runId: "run-1" }),
  useSearchParams: () => new URLSearchParams(),
}));

const WORKSPACE = {
  id: "ws-1",
  name: "Institutional Alpha",
  slug: "institutional-alpha",
  description: "Primary desk",
  owner_id: "user-1",
  status: "active",
  current_user_role: "owner" as const,
  permissions: ["research:read", "research:create", "report:generate", "report:export"],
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

describe("Research Overview, Creation Wizard, and Workflow Tracking", () => {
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
  });

  it("renders workspace dashboard counts and recent research runs", async () => {
    vi.spyOn(researchService, "listResearchRuns").mockResolvedValue({
      items: [
        {
          id: "run-1",
          workspace_id: "ws-1",
          title: "Acme FY2025 Memo",
          query: "Evaluate Acme FY2025 financials",
          research_category: "company_research",
          target_company_id: "comp-1",
          target_portfolio_id: null,
          parent_run_id: null,
          is_archived: false,
          correlation_id: "corr-1",
          context_version: 1,
          status: "completed",
          research_context: {},
          error_category: null,
          error_message: null,
          created_by_user_id: "user-1",
          started_at: "2026-12-06T09:00:00Z",
          completed_at: "2026-12-06T09:01:00Z",
          created_at: "2026-12-06T09:00:00Z",
          updated_at: "2026-12-06T09:01:00Z",
          qa_status: "passed",
          latest_report_id: "rep-1",
          latest_report_version: 1,
        },
        {
          id: "run-2",
          workspace_id: "ws-1",
          title: "Beta Risk Audit",
          query: "Risk assessment",
          research_category: "risk_analysis",
          target_company_id: null,
          target_portfolio_id: null,
          parent_run_id: null,
          is_archived: false,
          correlation_id: "corr-2",
          context_version: 1,
          status: "failed",
          research_context: {},
          error_category: "tool_failure",
          error_message: "Timeout",
          created_by_user_id: "user-1",
          started_at: null,
          completed_at: null,
          created_at: "2026-12-06T09:02:00Z",
          updated_at: "2026-12-06T09:02:00Z",
          qa_status: "failed",
          latest_report_id: null,
          latest_report_version: null,
        },
      ],
      total: 2,
      limit: 100,
      offset: 0,
    });
    vi.spyOn(reportsService, "listReports").mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
    vi.spyOn(dataService, "listPortfolios").mockResolvedValue({
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(qualityService, "getQualityMetrics").mockResolvedValue({
      workspace_id: "ws-1",
      total_qa_reports: 2,
      qa_status_counts: { passed: 1, failed: 1 },
      qa_pass_rate: 0.5,
      total_verified_claims: 12,
      total_unsupported_claims: 1,
      total_contradicted_claims: 0,
      total_unverifiable_claims: 0,
      guardrail_violation_count: 0,
      guardrail_blocked_count: 0,
      evaluation_run_count: 1,
      latest_evaluation_pass_rate: 1.0,
      feedback_count: 0,
      average_qa_latency_ms: 85,
    });

    render(<OverviewPage />);
    await waitFor(() => {
      expect(screen.getByText("Acme FY2025 Memo")).toBeInTheDocument();
    });
    expect(screen.getByText("Beta Risk Audit")).toBeInTheDocument();
    expect(screen.getByText(/QA pass rate: 50%/i)).toBeInTheDocument();
  });

  it("enforces 4-step creation validation and launches workflow", async () => {
    vi.spyOn(dataService, "listCompanies").mockResolvedValue({
      items: [
        {
          id: "comp-1",
          workspace_id: "ws-1",
          name: "Acme Technologies",
          legal_name: null,
          description: null,
          sector: "TECH",
          industry: "SOFTWARE",
          country: "US",
          exchange: "NASDAQ",
          currency: "USD",
          website: null,
          identifiers: {},
          created_at: "2026-12-01T00:00:00Z",
          updated_at: "2026-12-01T00:00:00Z",
        },
      ],
      total: 1,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(dataService, "listPortfolios").mockResolvedValue({
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(dataService, "listEvidence").mockResolvedValue({
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(researchService, "listAgents").mockResolvedValue({
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });
    const createSpy = vi.spyOn(researchService, "createResearchRun").mockResolvedValue({
      run: {
        id: "new-run-99",
        workspace_id: "ws-1",
        title: "Acme Memo",
        query: "Analyze Acme margins and cash flow",
        research_category: "comprehensive_investment_research",
        target_company_id: "comp-1",
        target_portfolio_id: null,
        parent_run_id: null,
        is_archived: false,
        correlation_id: "c",
        context_version: 1,
        status: "completed",
        research_context: {},
        error_category: null,
        error_message: null,
        created_by_user_id: "user-1",
        started_at: null,
        completed_at: null,
        created_at: "2026-12-06T09:00:00Z",
        updated_at: "2026-12-06T09:00:00Z",
        qa_status: "passed",
        latest_report_id: null,
        latest_report_version: null,
      },
      plan: null,
      workflow: null,
      tasks: [],
      outputs: [],
      events: [],
    });

    render(<NewResearchPage />);
    // Attempt continuing with empty objective shows validation error
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));
    expect(screen.getByRole("alert")).toHaveTextContent(/at least 3 characters/i);

    fireEvent.change(screen.getByLabelText(/Research Objective/i), {
      target: { value: "Analyze Acme margins and cash flow" },
    });
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));
    // Step 2: Scope
    await waitFor(() => {
      expect(screen.getByText(/Step 2 — Supported Scope/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));
    // Step 3: Agents & Plan shows Portfolio agent auto-skipped without portfolio
    expect(screen.getByText(/Auto-Skipped/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));
    // Step 4: Launch
    fireEvent.click(screen.getByRole("button", { name: /Launch Research Workflow/i }));

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledTimes(1);
    });
    expect(pushMock).toHaveBeenCalledWith("/research/new-run-99");
  });

  it("displays workflow status tasks and stops polling on terminal state", async () => {
    vi.spyOn(researchService, "getResearchRunDetail").mockResolvedValue({
      run: {
        id: "run-1",
        workspace_id: "ws-1",
        title: "Acme FY2025",
        query: "Analyze Acme",
        research_category: "company_research",
        target_company_id: "comp-1",
        target_portfolio_id: null,
        parent_run_id: null,
        is_archived: false,
        correlation_id: "corr-1",
        context_version: 1,
        status: "completed",
        research_context: {},
        error_category: null,
        error_message: null,
        created_by_user_id: "user-1",
        started_at: "2026-12-06T09:00:00Z",
        completed_at: "2026-12-06T09:01:00Z",
        created_at: "2026-12-06T09:00:00Z",
        updated_at: "2026-12-06T09:01:00Z",
        qa_status: "passed",
        latest_report_id: null,
        latest_report_version: null,
      },
      plan: null,
      workflow: null,
      tasks: [
        {
          id: "t-1",
          workspace_id: "ws-1",
          workflow_id: "wf-1",
          run_id: "run-1",
          task_key: "market_research_1",
          agent_type: "market_research",
          agent_version: "1.0.0",
          status: "succeeded",
          attempt_count: 1,
          max_retries: 2,
          is_optional: false,
          priority: 1,
          error_category: null,
          error_message: null,
          started_at: null,
          completed_at: "2026-12-06T09:00:30Z",
          created_at: "2026-12-06T09:00:00Z",
          updated_at: "2026-12-06T09:00:30Z",
        },
      ],
      outputs: [],
      events: [],
    });
    const statusSpy = vi.spyOn(researchService, "getResearchStatusSummary").mockResolvedValue({
      run_id: "run-1",
      workspace_id: "ws-1",
      title: "Acme FY2025",
      status: "completed",
      research_category: "company_research",
      is_terminal: true,
      completed_steps: 1,
      failed_steps: 0,
      skipped_steps: 0,
      total_steps: 1,
      error_category: null,
      error_message: null,
      qa_status: "passed",
      tasks: [],
      updated_at: "2026-12-06T09:01:00Z",
    });
    vi.spyOn(qualityService, "listResearchFeedback").mockResolvedValue({
      items: [],
      total: 0,
      limit: 20,
      offset: 0,
    });

    render(<ResearchDetailPage />);
    await waitFor(() => {
      expect(screen.getByText(/market research/i)).toBeInTheDocument();
    });
    expect(statusSpy).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: /Generate Report/i })).toBeInTheDocument();
  });
});
