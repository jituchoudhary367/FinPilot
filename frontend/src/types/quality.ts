export type FeedbackCategory =
  | "factual_error"
  | "evidence_gap"
  | "calculation_mismatch"
  | "unsupported_claim"
  | "clarity"
  | "policy_concern"
  | "missing_research_area"
  | "incorrect_risk_assessment"
  | "incomplete_report"
  | "other";

export type FeedbackSeverity = "low" | "medium" | "high" | "critical";

export interface QualityGateOutcome {
  id: string;
  gate_name: string;
  metric_name: string;
  threshold_value: string | number | null;
  observed_value: string | number | null;
  severity: string;
  is_blocking: boolean;
  passed: boolean;
  research_category: string;
  policy_version: string;
  reason: string;
  created_at: string;
}

export interface ResearchQAReport {
  qa_id: string;
  workspace_id: string;
  research_id: string;
  workflow_id: string | null;
  qa_version: number;
  rerun_reason: string | null;
  qa_status: string;
  overall_score: string | number | null;
  dimension_scores: Record<string, unknown>;
  hard_failures: Array<Record<string, unknown>>;
  warnings: Array<Record<string, unknown>>;
  verified_claims: number;
  unsupported_claims: number;
  contradicted_claims: number;
  unverifiable_claims: number;
  numerical_discrepancies: Array<Record<string, unknown>>;
  missing_evidence: Array<Record<string, unknown>>;
  consistency_issues: Array<Record<string, unknown>>;
  policy_violations: Array<Record<string, unknown>>;
  completeness_issues: Array<Record<string, unknown>>;
  agent_level_results: Record<string, unknown>;
  quality_gate_results: QualityGateOutcome[];
  policy_version: string;
  evaluation_version: string;
  qa_latency_ms: number;
  created_at: string;
}

export interface GuardrailPolicy {
  id: string;
  policy_id: string;
  policy_name: string;
  policy_version: string;
  category: string;
  description: string;
  rules_config: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
}

export interface GuardrailViolation {
  id: string;
  workspace_id: string;
  research_id: string | null;
  agent_execution_id: string | null;
  stage: string;
  policy_id: string;
  policy_version: string;
  rule_code: string;
  severity: string;
  decision: string;
  agent_type: string | null;
  message: string;
  details: Record<string, unknown>;
  blocked: boolean;
  actor_user_id: string | null;
  created_at: string;
}

export interface EvaluationDataset {
  dataset_key: string;
  name: string;
  dataset_version: string;
  agent_type: string | null;
  research_category: string | null;
  description: string;
  case_count: number;
  checksum: string;
}

export interface EvaluationRun {
  id: string;
  workspace_id: string;
  dataset_id: string;
  dataset_key: string;
  dataset_version: string;
  evaluation_mode: string;
  target_agent_type: string | null;
  agent_version: string | null;
  prompt_version: string | null;
  model_provider: string | null;
  model_version: string | null;
  guardrail_policy_version: string;
  evaluation_code_version: string;
  execution_config: Record<string, unknown>;
  status: string;
  total_cases: number;
  passed_cases: number;
  failed_cases: number;
  hard_failure_count: number;
  dimension_summary: Record<string, unknown>;
  started_at: string;
  completed_at: string | null;
  created_at: string;
}

export interface RegressionComparison {
  id: string;
  workspace_id: string;
  baseline_run_id: string;
  candidate_run_id: string;
  regression_detected: boolean;
  severity: string;
  metric_deltas: Record<string, unknown>;
  regressions: Array<Record<string, unknown>>;
  improvements: Array<Record<string, unknown>>;
  summary: string;
  created_at: string;
}

export interface QualityMetrics {
  workspace_id: string;
  total_qa_reports: number;
  qa_status_counts: Record<string, number>;
  qa_pass_rate: number;
  total_verified_claims: number;
  total_unsupported_claims: number;
  total_contradicted_claims: number;
  total_unverifiable_claims: number;
  guardrail_violation_count: number;
  guardrail_blocked_count: number;
  evaluation_run_count: number;
  latest_evaluation_pass_rate: number | null;
  feedback_count: number;
  average_qa_latency_ms: number | null;
}

export interface QualityFeedbackRecord {
  id: string;
  workspace_id: string;
  research_id: string;
  report_id: string | null;
  agent_output_id: string | null;
  agent_type: string | null;
  claim_id: string | null;
  feedback_category: FeedbackCategory;
  severity: FeedbackSeverity;
  comment: string;
  suggested_correction: Record<string, unknown> | null;
  review_status: string;
  submitted_by_user_id: string;
  created_at: string;
}

export interface QualityFeedbackCreatePayload {
  research_id: string;
  report_id?: string | null;
  agent_output_id?: string | null;
  agent_type?: string | null;
  claim_id?: string | null;
  feedback_category: FeedbackCategory;
  severity?: FeedbackSeverity;
  comment: string;
  suggested_correction?: Record<string, unknown> | null;
}
