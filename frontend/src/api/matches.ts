/**
 * Matches between the user and the postings (backend/app/api/matches.py): match with
 * the rules (every posting, instant), ask the AI agents about one posting (a background
 * run), list the saved matches and open one. Only the caller's own matches.
 */
import { request } from "./client";

export type Category = "strong" | "partial" | "weak";
export type Group =
  | "matched"
  | "to_strengthen"
  | "missing"
  | "covered_by_alternative";

export interface SkillName {
  skill_id: string;
  names: { en: string; fr: string; ar: string };
}

export interface Opportunity {
  id: string;
  title: string;
  organization: string;
  kind: string;
  location: string | null;
  /** The posting's own language. */
  language: string;
  url: string | null;
  posted_on: string | null;
}

export interface MatchSummary {
  opportunity: Opportunity;
  /** The posting expired or was withdrawn (M13.5): shown as closed, no link to apply. */
  posting_closed: boolean;
  category: Category;
  score: number | null;
  produced_by: "rules" | "multi_agent";
  /** `agent`: show the sentences; `rules`: show `rules_explanation`. */
  explained_by: "agent" | "rules";
  /** The agent's one-sentence reason, in `language`; null for the rules. */
  headline: string | null;
  required_matched: number;
  required_total: number;
  top_matched: SkillName[];
  /** Required skills missing or to strengthen. */
  top_gaps: SkillName[];
  /** The required skills it matches rest only on what the student describes (D-051);
   * changes no category. */
  self_described_only: boolean;
  agent_run_id: string | null;
  language: "en" | "fr" | "ar";
  updated_at: string;
}

export interface CitedEvidence {
  id: string;
  source_id: string | null;
  type: string;
  /** Exactly as written in the source, never translated. */
  quote: string;
  language: "en" | "fr" | "ar" | "other";
}

export interface MatchedSkill extends SkillName {
  importance: "required" | "nice_to_have";
  group: Group;
  /** The posting's own words asking for it, in the posting's language. */
  raw_text: string;
  /** The narrower skill of the profile that covers it, e.g. postgresql for sql. */
  via: string | null;
  via_names: { en: string; fr: string; ar: string } | null;
  alternative_id: string | null;
  evidence: CitedEvidence | null;
}

export interface RulesExplanationItem {
  code: string;
  data: Record<string, unknown>;
}

/** One gap (backend/app/skills/gaps.py, M8.1): a skill missing or to strengthen. */
export interface Gap extends SkillName {
  /** 1 = most important: required missing, required weak, then nice to have. */
  priority: number;
  importance: "required" | "nice_to_have";
  kind: "missing" | "weak";
  /** The posting's own words asking for it. */
  raw_text: string;
  status: string | null;
  confidence: string | null;
}

export interface MatchDetail extends MatchSummary {
  level_fits: "yes" | "no" | "unknown" | null;
  explanation: string | null;
  next_step: string | null;
  rules_explanation: RulesExplanationItem[] | null;
  skills: MatchedSkill[];
  /** Missing and weak skills, most important first. */
  gaps: Gap[];
  /** Next steps for the gaps (M8.2), saved by "Find internships" (M8.3); else empty. */
  recommendations: Recommendation[];
}

/** One next step for one gap (backend/app/agents/development.py, `FinalRecommendation`).
 * `written_by: "rules"`: no sentences, only the resources. */
export interface Recommendation {
  skill_id: string;
  priority: number;
  importance: "required" | "nice_to_have";
  kind: "missing" | "weak";
  /** In the run's language; null when written by the rules. */
  project_idea: string | null;
  how_to_show: string | null;
  /** Copied from SkillGraph's checked list, never written by the AI. */
  resources: {
    id: string;
    title: string;
    url: string;
    type: string;
    language: string;
  }[];
  /** The skill's self-test, when the user can take it and hasn't passed it (M11.10). */
  self_test_id: string | null;
  written_by: "agent" | "rules";
}

/** Matches the user against every posting with the rules, and returns every match. */
export function matchWithRules(): Promise<MatchSummary[]> {
  return request<MatchSummary[]>("POST", "/matches");
}

/** Starts the AI agents' match of one posting in the background; open /runs/{id}. */
export function matchWithAgents(
  opportunityId: string,
): Promise<{ id: string }> {
  return request<{ id: string }>(
    "POST",
    `/matches/${encodeURIComponent(opportunityId)}/agent-run`,
  );
}

export function listMatches(): Promise<MatchSummary[]> {
  return request<MatchSummary[]>("GET", "/matches");
}

export function getMatch(opportunityId: string): Promise<MatchDetail> {
  return request<MatchDetail>(
    "GET",
    `/matches/${encodeURIComponent(opportunityId)}`,
  );
}
