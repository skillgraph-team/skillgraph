/**
 * Agent runs (backend/app/api/runs.py): one run and its timeline, for the run screen.
 * Only the caller's own runs; any other id answers 404 `not_found`.
 */
import { request } from "./client";

export type RunStatus = "running" | "succeeded" | "failed" | "stopped";
export type MessageStatus =
  | "pending"
  | "running"
  | "succeeded"
  | "failed"
  | "retrying";
export type AgentName =
  | "orchestrator"
  | "profile"
  | "evidence"
  | "opportunity"
  | "matching"
  | "development"
  | "single_agent";

/** One copy of a task's message: each status change of each task is one entry. */
export interface TimelineEntry {
  sequence: number;
  task_id: string | null;
  sender: AgentName;
  recipient: AgentName;
  /** A code, e.g. `judge_evidence`; shown as is. */
  task: string;
  status: MessageStatus | null;
  attempt: number;
  tokens_in: number;
  tokens_out: number;
  /** Only on the entry that closes an attempt (succeeded, failed, retrying). */
  duration_ms: number | null;
  error_code: string | null;
  at: string;
}

export interface RunError {
  code: string;
  /** The step that ended the run (failed or stopped runs). */
  step: string | null;
  /** The optional steps that failed (`optional_steps_failed`). */
  steps: string[];
}

export interface Run {
  id: string;
  workflow: string;
  system: "rules" | "single_agent" | "multi_agent";
  status: RunStatus;
  /** `step_failed`, or the limit reached: `max_llm_calls`, `max_tokens`, `max_time`. */
  stop_reason: string | null;
  error: RunError | null;
  language: "en" | "fr" | "ar";
  llm_calls: number;
  tokens_in: number;
  tokens_out: number;
  started_at: string;
  finished_at: string | null;
  /** What the run produced: for "build_profile", the changes since the last build; for
   * "match_opportunity", which posting was matched and how. */
  result: ProfileChanges | MatchRunResult | null;
  timeline: TimelineEntry[];
}

/** "match_opportunity"'s result (backend/app/services/matching_workflow.py). */
export interface MatchRunResult {
  opportunity_id: string;
  category: "strong" | "partial" | "weak";
  explained_by: "agent" | "rules";
}

/** "build_profile"'s result (backend/app/services/agent_profile.py). Skill ids, not names. */
export interface ProfileChanges {
  added: string[];
  removed: string[];
  changed: {
    skill_id: string;
    before: { status: string; confidence: string };
    after: { status: string; confidence: string };
  }[];
  unchanged: number;
  /** Skills the rules judged because the AI's check failed. Missing in older runs. */
  judged_by_rules?: string[];
}

/** Starts a workflow in the background (POST /runs); 409 `run_already_active` if one runs. */
export function startRun(workflow: "build_profile"): Promise<{ id: string }> {
  return request<{ id: string }>("POST", "/runs", { workflow });
}

export function getRun(id: string): Promise<Run> {
  return request<Run>("GET", `/runs/${encodeURIComponent(id)}`);
}
