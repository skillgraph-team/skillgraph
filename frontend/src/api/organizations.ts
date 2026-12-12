/**
 * Organizations, their postings and moderation (backend/app/api/organizations.py,
 * employer_postings.py, admin.py; M13.2, M13.3). The backend checks every role; the
 * screens only hide what a user can't do.
 */
import { request } from "./client";

export type OrganizationKind = "employer" | "university" | "training_center";

export interface Organization {
  id: string;
  name: string;
  kind: OrganizationKind;
  verified: boolean;
  verified_at: string | null;
  created_at: string;
  /** The caller's role; null for a platform admin who isn't a member. */
  my_role: "admin" | "member" | null;
}

export type PostingStatus = "pending" | "approved" | "rejected" | "withdrawn" | "expired";
export type RejectionReason =
  | "spam"
  | "suspected_scam"
  | "not_entry_level"
  | "incomplete"
  | "duplicate"
  | "other";
export const REJECTION_REASONS: RejectionReason[] = [
  "spam",
  "suspected_scam",
  "not_entry_level",
  "incomplete",
  "duplicate",
  "other",
];

export interface Posting {
  id: string;
  organization_id: string | null;
  organization: string;
  title: string;
  kind: "internship" | "job";
  description: string;
  language: "en" | "fr";
  location: string | null;
  url: string | null;
  posted_on: string | null;
  closes_on: string | null;
  status: PostingStatus;
  rejection_reason: RejectionReason | null;
  /** For moderators (M13.5): `short_description`, `no_skills_found`. */
  quality_flags?: string[];
  created_at: string;
}

/** What an employer fills in; `location`, `url` and `closes_on` are optional. */
export interface PostingFields {
  title: string;
  kind: "internship" | "job";
  description: string;
  language: "en" | "fr";
  location: string | null;
  url: string | null;
  closes_on: string | null;
}

const org = (id: string) => `/organizations/${encodeURIComponent(id)}`;

export function listMyOrganizations(): Promise<Organization[]> {
  return request<Organization[]>("GET", "/organizations");
}

export function createOrganization(name: string, kind: OrganizationKind): Promise<Organization> {
  return request<Organization>("POST", "/organizations", { name, kind });
}

export function getOrganization(id: string): Promise<Organization> {
  return request<Organization>("GET", org(id));
}

export function listPostings(orgId: string): Promise<Posting[]> {
  return request<Posting[]>("GET", `${org(orgId)}/postings`);
}

export function submitPosting(orgId: string, fields: PostingFields): Promise<Posting> {
  return request<Posting>("POST", `${org(orgId)}/postings`, fields);
}

export function editPosting(
  orgId: string,
  postingId: string,
  fields: PostingFields,
): Promise<Posting> {
  return request<Posting>("PATCH", `${org(orgId)}/postings/${encodeURIComponent(postingId)}`, fields);
}

export function withdrawPosting(orgId: string, postingId: string): Promise<Posting> {
  return request<Posting>(
    "POST",
    `${org(orgId)}/postings/${encodeURIComponent(postingId)}/withdraw`,
  );
}

// --- Platform admins --------------------------------------------------------------------

export function listUnverifiedOrganizations(): Promise<Organization[]> {
  return request<Organization[]>("GET", "/admin/organizations?unverified=true");
}

export function verifyOrganization(id: string): Promise<Organization> {
  return request<Organization>("POST", `/admin/organizations/${encodeURIComponent(id)}/verify`);
}

export function listPendingPostings(): Promise<Posting[]> {
  return request<Posting[]>("GET", "/admin/postings?status=pending");
}

export function approvePosting(id: string): Promise<Posting> {
  return request<Posting>("POST", `/admin/postings/${encodeURIComponent(id)}/approve`);
}

export function rejectPosting(id: string, reason: RejectionReason): Promise<Posting> {
  return request<Posting>("POST", `/admin/postings/${encodeURIComponent(id)}/reject`, { reason });
}
