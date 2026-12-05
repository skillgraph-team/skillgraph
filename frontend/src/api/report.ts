/**
 * The user's report (backend/app/api/report.py, M8.4): the latest "Find internships" run
 * and, once it has succeeded, its matches, gaps and next steps. Start a new one with
 * `startRun("find_internships")` (api/runs.ts).
 */
import { request } from "./client";
import type { Opportunity, SkillName } from "./matches";
import type { RunError } from "./runs";

export interface ReportRun {
  id: string;
  status: "running" | "succeeded" | "failed" | "stopped";
  stop_reason: string | null;
  error: RunError | null;
  language: "en" | "fr" | "ar";
  started_at: string;
  finished_at: string | null;
  /** Agents sent a task so far, in order (opportunity, evidence, matching, development). */
  agents_reached: string[];
}

export interface ReportGap extends SkillName {
  priority: number;
  importance: "required" | "nice_to_have";
  kind: "missing" | "weak";
  /** The posting's own words, as written. */
  raw_text: string;
}

export interface ReportResource {
  id: string;
  title: string;
  /** From SkillGraph's checked list, never written by the AI. */
  url: string;
  type: string;
  language: string;
}

export interface ReportRecommendation extends SkillName {
  priority: number;
  importance: "required" | "nice_to_have";
  kind: "missing" | "weak";
  /** In the run's language; null when written by the rules (resources only). */
  project_idea: string | null;
  how_to_show: string | null;
  resources: ReportResource[];
  written_by: "agent" | "rules";
  /** The skill's self-test, when the user can take it and hasn't passed it (M11.10). */
  self_test_id: string | null;
}

export interface ReportMatch {
  opportunity: Opportunity;
  category: "strong" | "partial" | "weak";
  requirements_by: "multi_agent" | "rules";
  explained_by: "agent" | "rules";
  /** In the run's language. */
  headline: string | null;
  rechecked: (SkillName & { before_status: string; after_status: string })[];
  gaps: ReportGap[];
  recommendations: ReportRecommendation[];
  advised_by: "agent" | "rules" | null;
}

export interface Report {
  language: "en" | "fr" | "ar";
  postings_considered: number;
  /** How many postings the Opportunity Agent read during the run. */
  read_by_agent: number;
  /** Strongest first. */
  matches: ReportMatch[];
}

export interface ReportView {
  run: ReportRun;
  /** null until the run has succeeded. */
  report: Report | null;
}

/** The latest report; 404 `not_found` if "Find internships" was never started. */
export function getReport(): Promise<ReportView> {
  return request<ReportView>("GET", "/report");
}
