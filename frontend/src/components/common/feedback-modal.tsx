"use client";

import React, { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { submitFeedback } from "@/services/quality";
import type { FeedbackCategory, FeedbackSeverity, QualityFeedbackRecord } from "@/types/quality";

const FEEDBACK_CATEGORIES: Array<{ value: FeedbackCategory; label: string }> = [
  { value: "missing_research_area", label: "Missing Research Area" },
  { value: "evidence_gap", label: "Evidence Gap" },
  { value: "factual_error", label: "Factual Error" },
  { value: "calculation_mismatch", label: "Calculation Mismatch" },
  { value: "incorrect_risk_assessment", label: "Incorrect Risk Assessment" },
  { value: "incomplete_report", label: "Incomplete Report" },
  { value: "unsupported_claim", label: "Unsupported Claim" },
  { value: "clarity", label: "Clarity & Presentation" },
  { value: "policy_concern", label: "Policy / Safety Concern" },
  { value: "other", label: "Other" },
];

export function FeedbackFormCard({
  workspaceId,
  researchId,
  reportId,
  onSubmitted,
}: {
  workspaceId: string;
  researchId: string;
  reportId?: string | null;
  onSubmitted?: (record: QualityFeedbackRecord) => void;
}): React.JSX.Element {
  const [category, setCategory] = useState<FeedbackCategory>("missing_research_area");
  const [severity, setSeverity] = useState<FeedbackSeverity>("medium");
  const [comment, setComment] = useState("");
  const [claimId, setClaimId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>): Promise<void> {
    e.preventDefault();
    if (comment.trim().length < 5) {
      setError("Please enter at least 5 characters explaining the issue or iteration request.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const saved = await submitFeedback(workspaceId, {
        research_id: researchId,
        report_id: reportId ?? null,
        claim_id: claimId.trim() ? claimId.trim() : null,
        feedback_category: category,
        severity,
        comment: comment.trim(),
      });
      setComment("");
      setClaimId("");
      setSuccessMsg("Audit feedback recorded. Submit a rerun when ready to iterate.");
      onSubmitted?.(saved);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit feedback");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3 rounded-lg border border-border bg-card p-4">
      <div>
        <h4 className="text-sm font-semibold text-foreground">Submit Analyst Feedback</h4>
        <p className="text-xs text-muted-foreground">
          Feedback is stored in an auditable queue and does not automatically modify prompts or
          agent ground truth.
        </p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-1">
          <Label htmlFor="feedback-category">Category</Label>
          <select
            id="feedback-category"
            className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm"
            value={category}
            onChange={(e) => setCategory(e.target.value as FeedbackCategory)}
          >
            {FEEDBACK_CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1">
          <Label htmlFor="feedback-severity">Severity</Label>
          <select
            id="feedback-severity"
            className="flex h-9 w-full rounded-md border border-input bg-background px-3 py-1 text-sm"
            value={severity}
            onChange={(e) => setSeverity(e.target.value as FeedbackSeverity)}
          >
            <option value="low">Low</option>
            <option value="medium">Medium</option>
            <option value="high">High</option>
            <option value="critical">Critical</option>
          </select>
        </div>
      </div>
      <div className="space-y-1">
        <Label htmlFor="feedback-claim">Claim or Section Reference (optional)</Label>
        <Input
          id="feedback-claim"
          placeholder="e.g. gross_profit_margin or Risk Assessment"
          value={claimId}
          onChange={(e) => setClaimId(e.target.value)}
        />
      </div>
      <div className="space-y-1">
        <Label htmlFor="feedback-comment">Feedback Details</Label>
        <textarea
          id="feedback-comment"
          rows={3}
          className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
          placeholder="Describe missing evidence, disputed figure, or scope refinement..."
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
      </div>
      {error ? (
        <p className="text-xs font-medium text-destructive" role="alert">
          {error}
        </p>
      ) : null}
      {successMsg ? (
        <p className="text-xs font-medium text-emerald-700" role="status">
          {successMsg}
        </p>
      ) : null}
      <Button type="submit" size="sm" disabled={submitting}>
        {submitting ? "Recording Feedback..." : "Record Feedback"}
      </Button>
    </form>
  );
}
