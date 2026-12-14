/**
 * The menu's link to the notifications (M13.11), with the unread count. Read again on
 * every page change, so reading them on /notifications clears it; a failure just shows
 * no count (the menu mustn't break).
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, useLocation } from "react-router";

import { listNotifications } from "../api/notifications";
import { NavIcon } from "./NavIcon";

export function NotificationBell() {
  const { t } = useTranslation();
  const location = useLocation();
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    listNotifications()
      .then((list) => setUnread(list.unread))
      .catch(() => setUnread(0));
  }, [location.pathname]);

  return (
    <NavLink
      to="/notifications"
      aria-label={unread ? t("notifications.unread_label", { count: unread }) : undefined}
    >
      <NavIcon name="notifications" />
      <span>{t("nav.notifications")}</span>
      {unread > 0 && (
        <span className="badge notification-count" aria-hidden="true">
          {unread}
        </span>
      )}
    </NavLink>
  );
}
