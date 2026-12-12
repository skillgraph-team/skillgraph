/** New-match notifications and their preferences (backend/app/api/notifications.py, M13.10). */
import { request } from "./client";

export interface NotificationItem {
  id: string;
  /** `contact_request`: an organization would like to get in touch (M14.5). */
  kind: "new_match" | "contact_request";
  opportunity_id: string | null;
  title: string | null;
  organization: string;
  category: "strong" | "partial" | "weak" | null;
  read: boolean;
  created_at: string;
}

export interface NotificationList {
  items: NotificationItem[];
  unread: number;
}

export interface NotificationPreferences {
  match_alerts: boolean;
  weekly_digest: boolean;
}

export function listNotifications(): Promise<NotificationList> {
  return request<NotificationList>("GET", "/notifications");
}

export function markAllRead(): Promise<void> {
  return request<void>("POST", "/notifications/read", {});
}

export function getNotificationPreferences(): Promise<NotificationPreferences> {
  return request<NotificationPreferences>("GET", "/notifications/preferences");
}

export function setNotificationPreferences(
  preferences: NotificationPreferences,
): Promise<NotificationPreferences> {
  return request<NotificationPreferences>("PUT", "/notifications/preferences", preferences);
}

/** The weekly digest's unsubscribe link; works without logging in. */
export function unsubscribe(token: string): Promise<void> {
  return request<void>("POST", "/notifications/unsubscribe", { token });
}
