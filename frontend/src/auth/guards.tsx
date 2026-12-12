/**
 * Route guards.
 * - <RequireLogin>: anonymous visitors go to /login, which sends them back afterwards.
 * - <AnonymousOnly>: the login and sign-up pages send a logged-in user on: back to the
 *   page they first asked for, or to `then` (home by default; sign-up uses /welcome,
 *   M16.7). This is also what moves them on right after logging in, so the forms
 *   themselves never navigate.
 * - <LoggedInOr anonymous={...}>: the logged-in page, or something else for visitors
 *   (the home path: the landing page for visitors, the dashboard once logged in).
 *
 * The page to come back to travels in the router's state, not in the URL, so a link from
 * another site can't send someone elsewhere after they log in.
 */
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Navigate, useLocation } from "react-router";

import { useAuth } from "./context";
import { type FromState, safeReturnPath } from "./returnPath";

function Checking() {
  const { t } = useTranslation();
  return (
    <main>
      <p role="status">{t("auth.checking")}</p>
    </main>
  );
}

export function RequireLogin({ children }: { children: ReactNode }) {
  const { state } = useAuth();
  const location = useLocation();
  if (state.status === "loading") return <Checking />;
  if (state.status === "anonymous") {
    const from: FromState = { from: location.pathname + location.search };
    return <Navigate to="/login" replace state={from} />;
  }
  return children;
}

export function AnonymousOnly({ children, then = "/" }: { children: ReactNode; then?: string }) {
  const { state } = useAuth();
  const location = useLocation();
  if (state.status === "loading") return <Checking />;
  if (state.status === "logged-in") {
    return <Navigate to={safeReturnPath(location.state, then)} replace />;
  }
  return children;
}

export function LoggedInOr({ anonymous, children }: { anonymous: ReactNode; children: ReactNode }) {
  const { state } = useAuth();
  if (state.status === "loading") return <Checking />;
  return state.status === "logged-in" ? children : anonymous;
}
