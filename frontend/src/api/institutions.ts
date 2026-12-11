/**
 * Institution cohorts, analytics and training suggestions (backend/app/api/cohorts.py,
 * cohort_analytics.py; M15.2–M15.4). Every count under 10 comes back as null: the
 * screen shows "too few students", never a guess.
 */
import { request } from "./client";

export interface Cohort {
  id: string;
  name: string;
  code: string;
  closed: boolean;
  created_at: string;
  /** Linked students; null when fewer than 10. */
  linked: number | null;
}

type Names = { en: string; fr: string; ar: string };

export interface SkillRow {
  skill_id: string;
  names: Names;
  total: number | null;
  claimed: number | null;
  demonstrated: number | null;
  assessed: number | null;
}

export interface GapRow {
  skill_id: string;
  names: Names;
  importance: string;
  matched: number | null;
  to_strengthen: number | null;
  missing: number | null;
}

export interface PostingGaps {
  posting_id: string;
  title: string;
  skills: GapRow[];
}

export interface Analytics {
  cohort_id: string | null;
  students: number | null;
  withheld: boolean;
  skills: SkillRow[];
  gaps: PostingGaps[];
}

export interface TrainingSuggestion {
  skill_id: string;
  priority: number;
  suggestion: string | null;
  why: string | null;
  figures: {
    skill_id: string;
    name: string;
    missing: number | null;
    to_strengthen: number | null;
    postings_asking: number;
  };
  resources: { id: string; title: string; url: string; type: string; language: string }[];
  written_by: "agent" | "rules";
}

export interface Training {
  withheld: boolean;
  students: number | null;
  suggestions: TrainingSuggestion[];
  explained_by: "agent" | "rules";
}

const org = (id: string) => `/organizations/${encodeURIComponent(id)}`;

export function listCohorts(orgId: string): Promise<Cohort[]> {
  return request<Cohort[]>("GET", `${org(orgId)}/cohorts`);
}

export function createCohort(orgId: string, name: string): Promise<Cohort> {
  return request<Cohort>("POST", `${org(orgId)}/cohorts`, { name });
}

export function getAnalytics(
  orgId: string,
  cohortId: string | null,
  postingIds: string[],
): Promise<Analytics> {
  const params = new URLSearchParams();
  if (cohortId) params.set("cohort_id", cohortId);
  for (const id of postingIds) params.append("posting_id", id);
  const query = params.toString();
  return request<Analytics>("GET", `${org(orgId)}/analytics${query ? `?${query}` : ""}`);
}

export function suggestTraining(
  orgId: string,
  cohortId: string | null,
  postingIds: string[],
  language: string,
): Promise<Training> {
  return request<Training>("POST", `${org(orgId)}/analytics/training`, {
    cohort_id: cohortId,
    posting_ids: postingIds,
    language,
  });
}
