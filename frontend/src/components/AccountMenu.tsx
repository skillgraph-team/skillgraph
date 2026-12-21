/** The menu (D-047): nothing while logged out; while logged in, a link with an icon to each
 * page, then log out. The frame (AppFrame.tsx) shows it as a sidebar. */
import { useTranslation } from "react-i18next";
import { NavLink, useNavigate } from "react-router";

import { useAuth } from "../auth/context";
import { NavIcon } from "./NavIcon";
import { NotificationBell } from "./NotificationBell";

export function AccountMenu() {
  const { t } = useTranslation();
  const auth = useAuth();
  const navigate = useNavigate();
  if (auth.state.status !== "logged-in") return null;

  return (
    <nav className="account-menu" aria-label={t("nav.label")}>
      <NavLink to="/" end>
        <NavIcon name="home" />
        <span>{t("nav.home")}</span>
      </NavLink>
      <NavLink to="/profile">
        <NavIcon name="profile" />
        <span>{t("nav.profile")}</span>
      </NavLink>
      <NavLink to="/sources">
        <NavIcon name="sources" />
        <span>{t("nav.sources")}</span>
      </NavLink>
      <NavLink to="/skills">
        <NavIcon name="skills" />
        <span>{t("nav.skills")}</span>
      </NavLink>
      <NavLink to="/matches">
        <NavIcon name="matches" />
        <span>{t("nav.matches")}</span>
      </NavLink>
      <NavLink to="/report">
        <NavIcon name="report" />
        <span>{t("nav.report")}</span>
      </NavLink>
      <NavLink to="/privacy">
        <NavIcon name="privacy" />
        <span>{t("nav.privacy")}</span>
      </NavLink>
      <NavLink to="/plan">
        <NavIcon name="plan" />
        <span>{t("nav.plan")}</span>
      </NavLink>
      <NavLink to="/organizations">
        <NavIcon name="organizations" />
        <span>{t("nav.organizations")}</span>
      </NavLink>
      <NotificationBell />
      {auth.state.user.is_platform_admin && (
        <NavLink to="/moderation">
          <NavIcon name="moderation" />
          <span>{t("nav.moderation")}</span>
        </NavLink>
      )}
      <button
        type="button"
        className="log-out"
        onClick={() =>
          void auth
            .logOut()
            .catch((error: unknown) => console.error("Logging out didn't reach the server", error))
            .finally(() => navigate("/login"))
        }
      >
        <NavIcon name="logout" />
        <span>{t("auth.log_out")}</span>
      </button>
    </nav>
  );
}
