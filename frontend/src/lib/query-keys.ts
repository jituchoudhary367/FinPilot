export const queryKeys = {
  auth: {
    me: ["auth", "me"] as const,
  },
  workspaces: {
    all: ["workspaces"] as const,
    detail: (workspaceId: string) => ["workspaces", workspaceId] as const,
    members: (workspaceId: string) => ["workspaces", workspaceId, "members"] as const,
    auditLogs: (workspaceId: string) => ["workspaces", workspaceId, "audit-logs"] as const,
  },
  research: {
    list: (workspaceId: string, filters?: Record<string, unknown>) =>
      ["research", workspaceId, "list", filters ?? {}] as const,
    detail: (workspaceId: string, runId: string) =>
      ["research", workspaceId, "detail", runId] as const,
    status: (workspaceId: string, runId: string) =>
      ["research", workspaceId, "status", runId] as const,
    agents: (workspaceId: string) => ["research", workspaceId, "agents"] as const,
  },
  reports: {
    list: (workspaceId: string, filters?: Record<string, unknown>) =>
      ["reports", workspaceId, "list", filters ?? {}] as const,
    detail: (workspaceId: string, reportId: string, version?: number) =>
      ["reports", workspaceId, "detail", reportId, version ?? "latest"] as const,
    versions: (workspaceId: string, reportId: string) =>
      ["reports", workspaceId, "versions", reportId] as const,
    exports: (workspaceId: string, reportId: string) =>
      ["reports", workspaceId, "exports", reportId] as const,
    shares: (workspaceId: string, reportId: string) =>
      ["reports", workspaceId, "shares", reportId] as const,
  },
  data: {
    companies: (workspaceId: string, search?: string) =>
      ["data", workspaceId, "companies", search ?? ""] as const,
    securities: (workspaceId: string) => ["data", workspaceId, "securities"] as const,
    portfolios: (workspaceId: string) => ["data", workspaceId, "portfolios"] as const,
    holdings: (workspaceId: string, portfolioId: string) =>
      ["data", workspaceId, "holdings", portfolioId] as const,
    sources: (workspaceId: string) => ["data", workspaceId, "sources"] as const,
    evidence: (workspaceId: string) => ["data", workspaceId, "evidence"] as const,
    statements: (workspaceId: string, companyId?: string) =>
      ["data", workspaceId, "statements", companyId ?? "all"] as const,
    marketData: (workspaceId: string, symbol?: string) =>
      ["data", workspaceId, "market", symbol ?? "all"] as const,
    economicData: (workspaceId: string) => ["data", workspaceId, "economic"] as const,
  },
  mcp: {
    servers: (workspaceId: string) => ["mcp", workspaceId, "servers"] as const,
    tools: (workspaceId: string, serverId?: string) =>
      ["mcp", workspaceId, "tools", serverId ?? "all"] as const,
    executions: (workspaceId: string) => ["mcp", workspaceId, "executions"] as const,
  },
  quality: {
    metrics: (workspaceId: string) => ["quality", workspaceId, "metrics"] as const,
    policies: (workspaceId: string) => ["quality", workspaceId, "policies"] as const,
    violations: (workspaceId: string) => ["quality", workspaceId, "violations"] as const,
    datasets: (workspaceId: string) => ["quality", workspaceId, "datasets"] as const,
    runs: (workspaceId: string) => ["quality", workspaceId, "runs"] as const,
    regressions: (workspaceId: string) => ["quality", workspaceId, "regressions"] as const,
  },
  operations: {
    usage: (workspaceId: string) => ["operations", workspaceId, "usage"] as const,
  },
};
