/**
 * The user's skills (backend/app/api/skills.py): list them, build them from the sources
 * (System A, the rules), and correct one (hide, dispute, note). Status and confidence
 * can't be changed: they follow from the evidence.
 */
import type { Language } from "../i18n/languages";
import { request } from "./client";

export type Status = "unverified" | "claimed" | "demonstrated" | "assessed";
export type Confidence = "low" | "medium" | "high";
export type Judgement = "supports" | "weak";
export type EvidenceType =
  | "cv_skills_list"
  | "cv_summary"
  | "cv_experience"
  | "cv_project"
  | "cv_education"
  | "certificate"
  | "repo_language"
  | "repo_dependency"
  | "repo_code"
  | "repo_readme"
  | "manual_project"
  | "portfolio_project"
  | "user_added"
  | "self_test"
  | "assessment";

/** How the CV and the code compare for a skill (evidence model section 11, D-048). */
export type CodeCheck =
  | "backed_by_code"
  | "trace_only"
  | "cv_only"
  | "code_only"
  | "not_checkable";

export interface Evidence {
  id: string;
  source_id: string | null;
  type: EvidenceType;
  /** Exactly as written in the source, never translated. */
  quote: string;
  location: Record<string, unknown>;
  language: "en" | "fr" | "ar" | "other";
  judgement: Judgement;
  reason_code: string;
  /** The Evidence Agent's sentence (System C), in the language of the run; null for the rules. */
  explanation: string | null;
}

export interface Skill {
  /** The user's skill row (used to correct it). */
  id: string;
  /** The skill list's id, e.g. "postgresql". */
  skill_id: string;
  names: { en: string; fr: string; ar: string };
  category: string | null;
  status: Status;
  confidence: Confidence;
  /** Why the status is what it is: a reason code, and the evidence that decided it. */
  reason: { code: string; evidence_id: string | null };
  hidden: boolean;
  disputed: boolean;
  note: string | null;
  /** Which system built it. */
  produced_by: "rules" | "multi_agent";
  /** The agent run that built it, for the link to its timeline; null for the rules. */
  agent_run_id: string | null;
  /** The language that run wrote in (the evidence `explanation`s); null for the rules. */
  agent_language: Language | null;
  /** null unless `repos` is "read", or when there's nothing to compare. */
  code_check: CodeCheck | null;
  /** Nothing but the CV supports it (D-050); see `shownStatus` in skills/shownStatus.ts. */
  supported_by_cv_only: boolean;
  /** The same on every skill: GitHub repositories imported or not, and read or not by a
   * profile build since they were imported. */
  repos: "none" | "not_read" | "read";
  evidence: Evidence[];
}

export type SkillCorrection = Partial<
  Pick<Skill, "hidden" | "disputed" | "note">
>;

export function listSkills(): Promise<Skill[]> {
  return request<Skill[]>("GET", "/skills");
}

/** Builds the skills from all the user's sources with the rules (System A). */
export function buildSkills(): Promise<Skill[]> {
  return request<Skill[]>("POST", "/skills/build");
}

export function correctSkill(
  id: string,
  change: SkillCorrection,
): Promise<Skill> {
  return request<Skill>("PATCH", `/skills/${encodeURIComponent(id)}`, change);
}

/** A skill-list group above the user's skills (e.g. "SQL", "Databases"). */
export interface GroupNode {
  skill_id: string;
  names: { en: string; fr: string; ar: string };
}

/** `child_id` belongs under `parent_id` (postgresql → sql → databases). */
export interface Relation {
  child_id: string;
  parent_id: string;
}

export interface SkillRelations {
  groups: GroupNode[];
  relations: Relation[];
}

/** How the user's shown skills group in the skill list, for the graph (M16.4). */
export function getSkillRelations(): Promise<SkillRelations> {
  return request<SkillRelations>("GET", "/skills/relations");
}
