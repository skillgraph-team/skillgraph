/**
 * The page frame (D-047): while logged in, the menu is a sidebar beside the page (a bar
 * above it on narrow screens); logged out, a slim bar with the name and the language.
 * `#content` is where "Skip to content" lands.
 */
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { useAuth } from "../auth/context";
import { AccountMenu } from "./AccountMenu";
import { LanguageSwitcher } from "./LanguageSwitcher";
import { BrandMark } from "./NavIcon";

export function AppFrame({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const auth = useAuth();
  const loggedIn = auth.state.status === "logged-in";
  return (
    <div className={loggedIn ? "app-frame with-sidebar" : "app-frame"}>
      <header className="app-header">
        <Link className="brand" to="/">
          <BrandMark />
          <span>{t("app.name")}</span>
        </Link>
        <AccountMenu />
        <LanguageSwitcher />
      </header>
      <div id="content" className="app-content" tabIndex={-1}>
        {children}
      </div>
    </div>
  );
}
