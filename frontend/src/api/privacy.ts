/**
 * The student's privacy endpoints (docs/design/sharing.md): the visibility setting
 * (backend/app/api/sharing.py, M14.2), who viewed the profile (M14.7) and the contact
 * requests inbox (backend/app/api/contact_requests.py, M14.5).
 */
import { request } from "./client";

export type SharingLevel = "hidden" | "skills" | "skills_with_evidence";

export const SHARING_LEVELS: SharingLevel[] = ["hidden", "skills", "skills_with_evidence"];

export interface SharingSetting {
  level: SharingLevel;
  /** When the student agreed to the consent text; null while hidden. */
  consented_at: string | null;
  /** They agreed to an older text: what the new one adds isn't shared until they agree again. */
  text_changed: boolean;
}

/** One organization that saw the profile in the last 12 months (never which member). */
export interface ProfileViews {
  organization: string;
  /** Times the student appeared in its search results. */
  listed: number;
  /** Times it opened or compared the student's card. */
  viewed: number;
  last_at: string;
}

export type ContactStatus =
  | "pending"
  | "accepted"
  | "declined"
  | "withdrawn"
  | "cancelled"
  | "expired";

export interface ContactRequest {
  id: string;
  organization: string;
  /** The organization's message, in the language it wrote it in. */
  message: string;
  /** The posting it's about, if any. */
  posting: string | null;
  status: ContactStatus;
  share_github: boolean;
  created_at: string;
  expires_at: string;
}

export function getSharing(): Promise<SharingSetting> {
  return request<SharingSetting>("GET", "/profile/sharing");
}

/** A level above `hidden` needs `consent: true` (the student ticked the consent text). */
export function setSharing(level: SharingLevel, consent: boolean): Promise<SharingSetting> {
  return request<SharingSetting>("PUT", "/profile/sharing", { level, consent });
}

export function getProfileViews(): Promise<ProfileViews[]> {
  return request<ProfileViews[]>("GET", "/profile/sharing/views");
}

export function listContactRequests(): Promise<ContactRequest[]> {
  return request<ContactRequest[]>("GET", "/profile/contact-requests");
}

export function acceptContactRequest(id: string, shareGithub: boolean): Promise<void> {
  return request<void>("POST", `/profile/contact-requests/${encodeURIComponent(id)}/accept`, {
    share_github: shareGithub,
  });
}

export function declineContactRequest(id: string): Promise<void> {
  return request<void>("POST", `/profile/contact-requests/${encodeURIComponent(id)}/decline`, {});
}

/** An accepted contact: the organization stops seeing the student's details. */
export function withdrawContactRequest(id: string): Promise<void> {
  return request<void>("POST", `/profile/contact-requests/${encodeURIComponent(id)}/withdraw`, {});
}
