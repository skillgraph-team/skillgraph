/**
 * The roles the user most likely fits (backend/app/api/roles.py, M21.1): worked out from
 * the profile each time, best first.
 */
import { request } from "./client";
import type { Category, SkillName } from "./matches";

export interface RoleSkill extends SkillName {
  importance: "required" | "nice_to_have";
}

export interface RoleFit {
  role_id: string;
  names: { en: string; fr: string; ar: string };
  category: Category;
  required_matched: number;
  required_total: number;
  /** The required skills it matches rest only on what the student describes (D-051). */
  self_described_only: boolean;
  matched: RoleSkill[];
  to_strengthen: RoleSkill[];
  missing: RoleSkill[];
  /** The user's open internships of this kind, at most 3, best first. */
  opportunities: { id: string; title: string; organization: string; category: Category }[];
}

export function listRoles(): Promise<RoleFit[]> {
  return request<RoleFit[]>("GET", "/roles");
}
