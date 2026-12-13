import React from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import DataSourcesPage from "@/app/data-sources/page";
import LoginPage from "@/app/login/page";
import OperationsPage from "@/app/operations/page";
import HomePage from "@/app/page";
import RegisterPage from "@/app/register/page";
import * as authProvider from "@/components/auth/auth-provider";
import { AppShell } from "@/components/layout/app-shell";
import * as dataService from "@/services/data";
import * as mcpService from "@/services/mcp";
import * as operationsService from "@/services/operations";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/operations",
  useParams: () => ({}),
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
  permissions: ["research:read"],
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};

const USER = {
  id: "user-1",
  full_name: "Ada Lovelace",
  email: "ada@example.com",
  status: "active",
  email_verified: true,
  created_at: "2026-12-01T00:00:00Z",
  last_login_at: null,
};

describe("Production Workbench Shell, Operations, & MCP Governance", () => {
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

  it("prevents nested AppShell from rendering duplicate navigation headers", () => {
    render(
      <AppShell>
        <AppShell>
          <div>Workbench Body</div>
        </AppShell>
      </AppShell>
    );

    expect(screen.getAllByLabelText("Main navigation")).toHaveLength(1);
    expect(screen.getByText("Workbench Body")).toBeInTheDocument();
  });

  it("renders workspace token budget warning in OperationsPage when utilization >= 80%", async () => {
    vi.spyOn(operationsService, "getWorkspaceOperationsUsage").mockResolvedValue({
      workspace_id: "ws-1",
      window_hours: 24,
      tokens_used_24h: 425000,
      tokens_used_total: 1250000,
      daily_token_budget: 500000,
      budget_utilization_pct: 85.0,
      mcp_calls_24h: 34,
      export_storage_bytes: 204800,
      active_research_runs: 2,
      workspace_concurrency_limit: 4,
    });

    render(<OperationsPage />);

    await waitFor(() => {
      expect(screen.getByText("Approaching Daily LLM Token Budget")).toBeInTheDocument();
    });
    expect(screen.getByText("425,000")).toBeInTheDocument();
    expect(screen.getByText("85.00%")).toBeInTheDocument();
  });

  it("allows workspace owner to approve discovered MCP tools in DataSourcesPage", async () => {
    vi.spyOn(dataService, "listSources").mockResolvedValue({
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(dataService, "listCompanies").mockResolvedValue({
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
    vi.spyOn(mcpService, "listMCPServers").mockResolvedValue({
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(mcpService, "listMCPTools").mockResolvedValue({
      items: [
        {
          id: "tool-1",
          workspace_id: "ws-1",
          server_id: "srv-1",
          tool_name: "get_company_filings",
          provider_code: "SEC_EDGAR",
          description: "Fetch SEC EDGAR filing metadata",
          permission_classification: "read_only",
          data_category: "filings",
          access_mode: "read_only",
          approval_status: "pending_approval",
          is_enabled: false,
          is_available: true,
          schema_fingerprint: "abcdef1234567890",
          discovered_at: "2026-12-10T00:00:00Z",
          approved_at: null,
        },
      ],
      total: 1,
      limit: 50,
      offset: 0,
    });
    vi.spyOn(mcpService, "listMCPExecutions").mockResolvedValue({
      items: [],
      total: 0,
      limit: 25,
      offset: 0,
    });
    vi.spyOn(mcpService, "getMCPTelemetry").mockResolvedValue(null as never);
    const approveSpy = vi.spyOn(mcpService, "approveMCPTool").mockResolvedValue({} as never);

    render(<DataSourcesPage />);

    const toolsTab = await screen.findByRole("tab", { name: /Governed Tools \(1\)/i });
    fireEvent.click(toolsTab);

    const approveBtn = await screen.findByRole("button", { name: /Approve/i });
    fireEvent.click(approveBtn);

    await waitFor(() => {
      expect(approveSpy).toHaveBeenCalledWith("ws-1", "tool-1");
    });
  });

  it("renders editorial landing page, interactive workflow, evidence lineage, and product showcase", async () => {
    render(<HomePage />);

    expect(
      screen.getByText(/Financial intelligence, with deeper reasoning\./i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Better decisions begin with better research\./i)).toBeInTheDocument();
    expect(screen.getByText(/See the bigger financial picture\./i)).toBeInTheDocument();
    expect(screen.getByText(/Decision-Support Boundary:/i)).toBeInTheDocument();

    // Interactive Evidence Inspector
    const macroClaimBtn = await screen.findByRole("button", {
      name: /Inflation moderation supports margin stability/i,
    });
    fireEvent.click(macroClaimBtn);
    expect(
      await screen.findByText(/FRED CPI Series vs\. Regional Central Bank Release/i)
    ).toBeInTheDocument();

    // Interactive Product Showcase Tab
    const reportsTab = await screen.findByRole("tab", { name: /Research Reports/i });
    fireEvent.click(reportsTab);
    expect(
      await screen.findByText(/Immutable 13-section reports with SHA-256/i)
    ).toBeInTheDocument();
  });

  it("renders editorial Login and Register pages with password rule feedback", () => {
    render(<LoginPage />);
    expect(screen.getByText(/Return to your research workspace\./i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Sign In to Workspace/i })).toBeInTheDocument();

    render(<RegisterPage />);
    expect(screen.getByText(/Create an institutional research identity\./i)).toBeInTheDocument();
    expect(screen.getByText("10+ characters")).toBeInTheDocument();
    expect(screen.getByText("At least one digit")).toBeInTheDocument();
  });
});
