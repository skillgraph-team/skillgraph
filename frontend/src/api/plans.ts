/** Plan, usage and activation codes (backend/app/api/plans.py; M16.1, M16.3, D-027, D-028). */
import { request } from "./client";

export type LimitName =
  | "agent_runs_per_week"
  | "documents"
  | "active_postings"
  | "contact_requests_per_week";

export interface LimitUsage {
  limit: LimitName;
  used: number;
  max: number;
  /** When the count starts again (Monday 00:00 UTC); null: it never resets. */
  resets_at: string | null;
}

export interface PlanUsage {
  plan: "free" | "premium";
  /** When premium from an activation code ends; null on free. */
  plan_expires_at: string | null;
  limits: LimitUsage[];
}

export function getMyPlan(): Promise<PlanUsage> {
  return request<PlanUsage>("GET", "/account/plan");
}

export function redeemMyCode(code: string): Promise<PlanUsage> {
  return request<PlanUsage>("POST", "/account/plan/redeem", { code });
}

export function getOrganizationPlan(orgId: string): Promise<PlanUsage> {
  return request<PlanUsage>("GET", `/organizations/${encodeURIComponent(orgId)}/plan`);
}

export function redeemOrganizationCode(orgId: string, code: string): Promise<PlanUsage> {
  return request<PlanUsage>("POST", `/organizations/${encodeURIComponent(orgId)}/plan/redeem`, { code });
}
