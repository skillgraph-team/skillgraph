/** In the header: nothing while logged out; links to the pages and log out while logged in. */
import { useTranslation } from "react-i18next";
import { NavLink, useNavigate } from "react-router";

import { useAuth } from "../auth/context";
import { NotificationBell } from "./NotificationBell";

export function AccountMenu() {
  const { t } = useTranslation();
  const auth = useAuth();
  const navigate = useNavigate();
  if (auth.state.status !== "logged-in") return null;

  return (
    <nav className="account-menu" aria-label={t("nav.label")}>
      <NavLink to="/" end>
        {t("nav.home")}
      </NavLink>
      <NavLink to="/profile">{t("nav.profile")}</NavLink>
      <NavLink to="/sources">{t("nav.sources")}</NavLink>
      <NavLink to="/skills">{t("nav.skills")}</NavLink>
      <NavLink to="/matches">{t("nav.matches")}</NavLink>
      <NavLink to="/report">{t("nav.report")}</NavLink>
      <NavLink to="/privacy">{t("nav.privacy")}</NavLink>
      <NavLink to="/plan">{t("nav.plan")}</NavLink>
      <NavLink to="/organizations">{t("nav.organizations")}</NavLink>
      <NotificationBell />
      {auth.state.user.is_platform_admin && (
        <NavLink to="/moderation">{t("nav.moderation")}</NavLink>
      )}
      <button type="button" onClick={() => void auth.logOut().then(() => navigate("/login"))}>
        {t("auth.log_out")}
      </button>
    </nav>
  );
}
