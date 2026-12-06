export type ResearchCategory =
  | "company_research"
  | "financial_performance"
  | "risk_analysis"
  | "portfolio_analysis"
  | "macroeconomic_research"
  | "comprehensive_investment_research";

export type ResearchWorkflowStatus =
  | "created"
  | "planned"
  | "queued"
  | "running"
  | "partially_completed"
  | "completed"
  | "failed"
  | "cancelled";

export type AgentExecutionStatus =
  "pending" | "queued" | "running" | "retrying" | "succeeded" | "failed" | "skipped" | "cancelled";

export interface ResearchRun {
  id: string;
  workspace_id: string;
  title: string | null;
  query: string;
  research_category: ResearchCategory;
  target_company_id: string | null;
  target_portfolio_id: string | null;
  parent_run_id: string | null;
  is_archived: boolean;
  correlation_id: string;
  context_version: number;
  status: ResearchWorkflowStatus;
  research_context: Record<string, unknown>;
  error_category: string | null;
  error_message: string | null;
  created_by_user_id: string;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
  qa_status: string | null;
  latest_report_id: string | null;
  latest_report_version: number | null;
}

export interface AgentSelectionDecision {
  agent_type: string;
  status: "selected" | "skipped";
  reason: string;
}

export interface WorkflowPlan {
  id: string;
  workspace_id: string;
  run_id: string;
  plan_version: number;
  planner_type: string;
  selected_agents: AgentSelectionDecision[];
  plan_payload: {
    tasks?: Array<{
      task_key: string;
      agent_type: string;
      agent_version: string;
      is_optional: boolean;
      priority: number;
    }>;
    dependencies?: Array<{
      upstream_task_key: string;
      downstream_task_key: string;
      dependency_type: string;
    }>;
  };
  validation_status: string;
  validation_errors: string[];
  created_at: string;
}

export interface WorkflowTask {
  id: string;
  workspace_id: string;
  workflow_id: string;
  run_id: string;
  task_key: string;
  agent_type: string;
  agent_version: string;
  status: AgentExecutionStatus;
  attempt_count: number;
  max_retries: number;
  is_optional: boolean;
  priority: number;
  error_category: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkflowExecution {
  id: string;
  workspace_id: string;
  run_id: string;
  plan_id: string;
  status: ResearchWorkflowStatus;
  budget_config: Record<string, unknown>;
  steps_executed: number;
  total_cost_usd: string | number;
  error_category: string | null;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkflowEvent {
  id: string;
  workspace_id: string;
  run_id: string;
  workflow_id: string | null;
  task_id: string | null;
  sequence_number: number;
  event_type: string;
  from_state: string | null;
  to_state: string | null;
  message: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface AgentOutputRecord {
  id: string;
  workspace_id: string;
  run_id: string;
  task_id: string;
  agent_type: string;
  agent_version: string;
  output_schema_version: string;
  status: AgentExecutionStatus;
  summary: string;
  findings: Array<Record<string, unknown>>;
  assumptions: string[];
  limitations: string[];
  unresolved_questions: string[];
  evidence_refs: Array<Record<string, unknown>>;
  calculation_refs: string[];
  confidence_score: string | number;
  confidence_rationale: string;
  raw_payload: Record<string, unknown>;
  created_at: string;
}

export interface WorkflowDetailResponse {
  run: ResearchRun;
  plan: WorkflowPlan | null;
  workflow: WorkflowExecution | null;
  tasks: WorkflowTask[];
  outputs: AgentOutputRecord[];
  events: WorkflowEvent[];
}

export interface ResearchStatusSummary {
  run_id: string;
  workspace_id: string;
  title: string | null;
  status: ResearchWorkflowStatus;
  research_category: ResearchCategory;
  is_terminal: boolean;
  completed_steps: number;
  failed_steps: number;
  skipped_steps: number;
  total_steps: number;
  error_category: string | null;
  error_message: string | null;
  qa_status: string | null;
  tasks: Array<{
    id: string;
    task_key: string;
    agent_type: string;
    status: AgentExecutionStatus;
    attempt_count: number;
    max_retries: number;
    is_optional: boolean;
    error_category: string | null;
    error_message: string | null;
    started_at: string | null;
    completed_at: string | null;
  }>;
  updated_at: string;
}

export interface AgentRegistration {
  id: string;
  agent_key: string;
  agent_type: string;
  name: string;
  version: string;
  description: string;
  capabilities: string[];
  allowed_mcp_tools: string[];
  output_schema_version: string;
  is_active: boolean;
  created_at: string;
}

export interface ResearchRunCreatePayload {
  title?: string;
  query: string;
  research_category?: ResearchCategory;
  target_company_id?: string | null;
  target_portfolio_id?: string | null;
  parent_run_id?: string | null;
  tickers?: string[];
  parameters?: Record<string, unknown>;
  evidence_ids?: string[];
  calculation_ids?: string[];
  execute_immediately?: boolean;
}

export interface ResearchRunUpdatePayload {
  title?: string;
  is_archived?: boolean;
}

export interface ResearchRunRerunPayload {
  title?: string;
  query?: string;
  tickers?: string[];
  parameters?: Record<string, unknown>;
  reason?: string;
  execute_immediately?: boolean;
}
