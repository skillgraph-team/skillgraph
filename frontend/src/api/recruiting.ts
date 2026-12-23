/**
 * The recruiter endpoints for members of a verified employer (docs/design/sharing.md):
 * candidate search and cards (backend/app/api/candidates.py, M14.3), comparison against
 * a posting (M14.4), contact requests (backend/app/api/contacts.py, M14.5), and the skill
 * list to pick from (`GET /skills/catalog`, M14.6). Candidates are pseudonymous codes.
 */
import { request } from "./client";
import type { Category, RulesExplanationItem, SkillName } from "./matches";
import type { SharingLevel } from "./privacy";

export type Status = "unverified" | "claimed" | "demonstrated" | "assessed";
export type Confidence = "low" | "medium" | "high";

export const STATUSES: Status[] = ["claimed", "demonstrated", "assessed"];
export const CONFIDENCES: Confidence[] = ["low", "medium", "high"];

/** Only when the candidate shares `skills_with_evidence`. */
export interface EvidenceSummary {
  /** cv, github_repo, project, certificate, self_test, assessment or user_added. */
  kind: string;
  /** `YYYY-MM`. */
  month: string;
  reason_code: string;
}

export interface CandidateSkill extends SkillName {
  status: Status;
  confidence: Confidence;
  /** Only the candidate's own words support it; null: they haven't agreed to share that. */
  self_described: boolean | null;
  evidence: EvidenceSummary[];
}

export interface CandidateCard {
  code: string;
  level: SharingLevel;
  studies: { degree: string | null; field_of_study: string | null }[];
  skills: CandidateSkill[];
}

export interface CandidateQuery {
  skills: string[];
  minStatus: Status;
  minConfidence: Confidence;
}

/** `status` and `self_described` as on the card; both null for a missing skill. */
export interface ComparedSkill extends SkillName {
  status: Status | null;
  self_described: boolean | null;
}

export interface ComparedCandidate {
  code: string;
  level: SharingLevel;
  category: Category;
  level_fits: "yes" | "no" | null;
  /** `agent`: show its text; `rules`: its text broke a guardrail or failed. */
  explained_by: "agent" | "rules";
  headline: string | null;
  explanation: string | null;
  next_step: string | null;
  rules_explanation: RulesExplanationItem[];
  matched: ComparedSkill[];
  covered_by_alternative: ComparedSkill[];
  to_strengthen: ComparedSkill[];
  missing: ComparedSkill[];
}

export interface Comparison {
  posting: { id: string; title: string; organization: string };
  candidates: ComparedCandidate[];
}

export interface SentRequest {
  id: string;
  code: string;
  /** Declined, expired and withdrawn all read `no_answer`. */
  status: "pending" | "accepted" | "no_answer";
  contact: { name: string | null; email: string; github: string | null } | null;
  created_at: string;
}

/** The studies as the student typed them, listed in the interface language's style. */
export function studiesText(card: CandidateCard, language: string): string {
  const unit = new Intl.ListFormat(language, { type: "unit", style: "short" });
  const list = new Intl.ListFormat(language, { type: "unit" });
  return list.format(
    card.studies
      .map((s) => unit.format([s.degree, s.field_of_study].filter((x): x is string => !!x)))
      .filter(Boolean),
  );
}

const org = (id: string) => `/organizations/${encodeURIComponent(id)}`;

export function getSkillCatalog(): Promise<SkillName[]> {
  return request<SkillName[]>("GET", "/skills/catalog");
}

export function searchCandidates(orgId: string, query: CandidateQuery): Promise<CandidateCard[]> {
  const params = new URLSearchParams();
  for (const skill of query.skills) params.append("skill", skill);
  params.set("min_status", query.minStatus);
  params.set("min_confidence", query.minConfidence);
  return request<CandidateCard[]>("GET", `${org(orgId)}/candidates?${params.toString()}`);
}

export function getCandidate(orgId: string, code: string): Promise<CandidateCard> {
  return request<CandidateCard>("GET", `${org(orgId)}/candidates/${encodeURIComponent(code)}`);
}

/** 2–5 codes against one approved posting; up to 5 AI calls, so it can take a minute. */
export function compareCandidates(
  orgId: string,
  postingId: string,
  codes: string[],
  language: string,
): Promise<Comparison> {
  return request<Comparison>("POST", `${org(orgId)}/candidates/compare`, {
    posting_id: postingId,
    codes,
    language,
  });
}

export function requestContact(
  orgId: string,
  code: string,
  message: string,
  opportunityId: string | null,
): Promise<SentRequest> {
  return request<SentRequest>(
    "POST",
    `${org(orgId)}/candidates/${encodeURIComponent(code)}/contact`,
    { message, opportunity_id: opportunityId },
  );
}

export function listSentRequests(orgId: string): Promise<SentRequest[]> {
  return request<SentRequest[]>("GET", `${org(orgId)}/contacts`);
}
