/**
 * Notifications (/notifications, logged-in; M13.11): strong new matches, newest first,
 * unread ones marked "New", each linking to the posting in search; "Mark all as read";
 * and the preferences (in-app alerts, weekly email), saved as soon as they change.
 */
import { useCallback, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  getNotificationPreferences,
  listNotifications,
  markAllRead,
  type NotificationList,
  type NotificationPreferences,
  setNotificationPreferences,
} from "../api/notifications";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

export function NotificationsPage() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const id = useId();
  const [list, setList] = useState<NotificationList | null>(null);
  const [preferences, setPreferences] = useState<NotificationPreferences | null>(null);
  const [saved, setSaved] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  const load = useCallback(() => {
    listNotifications()
      .then(setList)
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  useEffect(() => {
    load();
    getNotificationPreferences()
      .then(setPreferences)
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [load]);

  async function readAll() {
    try {
      await markAllRead();
      load();
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  async function change(next: NotificationPreferences) {
    setSaved(false);
    try {
      setPreferences(await setNotificationPreferences(next));
      setSaved(true);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <main className="profile-page">
      <h1>{t("notifications.title")}</h1>
      <p>{t("notifications.intro")}</p>
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {list?.items.length === 0 && <p className="empty-state">{t("notifications.none")}</p>}
      {list && list.unread > 0 && (
        <div className="buttons">
          <button type="button" onClick={() => void readAll()}>{t("notifications.mark_all")}</button>
        </div>
      )}
      <ul className="entries">
        {list?.items.map((n) => (
          <li key={n.id} className={n.read ? "entry" : "entry unread"}>
            {n.kind === "contact_request" ? (
              <strong>{t("notifications.contact_request", { organization: n.organization })}</strong>
            ) : (
              <strong><bdi>{n.title}</bdi></strong>
            )}
            <span className="dates">
              {n.kind === "new_match" && <><bdi>{n.organization}</bdi> · </>}
              {formatDate(new Date(n.created_at), language)}
            </span>
            <span>
              {n.category && (
                <span className={`match-category match-${n.category}`}>
                  {t(`matches.category.${n.category}`)}
                </span>
              )}
              {!n.read && <> {n.category && "· "}<span className="badge">{t("notifications.new")}</span></>}
            </span>
            {n.kind === "contact_request" ? (
              <Link to="/contact-requests">{t("notifications.see_request")}</Link>
            ) : (
              <Link to={`/opportunities/search?q=${encodeURIComponent(n.title ?? "")}`}>
                {t("notifications.see")}
              </Link>
            )}
          </li>
        ))}
      </ul>
      {preferences && (
        <section className="card stack" aria-labelledby={`${id}-prefs`}>
          <h2 id={`${id}-prefs`}>{t("notifications.preferences")}</h2>
          <label className="checkbox">
            <input type="checkbox" checked={preferences.match_alerts}
              onChange={(e) => void change({ ...preferences, match_alerts: e.target.checked })} />
            {t("notifications.match_alerts")}
          </label>
          <label className="checkbox">
            <input type="checkbox" checked={preferences.weekly_digest} aria-describedby={`${id}-hint`}
              onChange={(e) => void change({ ...preferences, weekly_digest: e.target.checked })} />
            {t("notifications.weekly_digest")}
          </label>
          <p className="hint" id={`${id}-hint`}>{t("notifications.digest_hint")}</p>
          {saved && <p role="status">{t("notifications.saved")}</p>}
        </section>
      )}
    </main>
  );
}
