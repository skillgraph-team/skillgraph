/**
 * The app's frame and its pages.
 *
 * /        home, logged-in users only (anonymous visitors go to /login)
 * /profile the user's profile, lists and password (logged-in users only)
 * /sources CV upload, GitHub import, and the list of sources (logged-in users only)
 * /skills  the user's skills, each with its evidence (logged-in users only)
 * /matches the postings, each with its match category (logged-in users only)
 * /matches/:opportunityId  one match: skills, evidence and explanation (logged-in users only)
 * /runs/:runId  one agent run, step by step (logged-in users only)
 * /report  the printable report: skills, best matches, gaps, next steps (logged-in users only)
 * /login   log in       /signup  sign up      (logged-in users are sent on)
 * /health  whether the backend and database work (anyone)
 *
 * The router itself (BrowserRouter) is added in main.tsx, so tests can use a MemoryRouter.
 */
import { Navigate, Route, Routes } from "react-router";

import { AuthProvider } from "./auth/AuthProvider";
import { AnonymousOnly, RequireLogin } from "./auth/guards";
import { AccountMenu } from "./components/AccountMenu";
import { LanguageSwitcher } from "./components/LanguageSwitcher";
import { HealthPage } from "./pages/HealthPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { MatchesPage } from "./pages/MatchesPage";
import { MatchPage } from "./pages/MatchPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ReportPage } from "./pages/ReportPage";
import { RunPage } from "./pages/RunPage";
import { SignUpPage } from "./pages/SignUpPage";
import { SkillsPage } from "./pages/SkillsPage";
import { SourcesPage } from "./pages/SourcesPage";

export function App() {
  return (
    <AuthProvider>
      <header className="app-header">
        <LanguageSwitcher />
        <AccountMenu />
      </header>
      <Routes>
        <Route
          path="/"
          element={
            <RequireLogin>
              <HomePage />
            </RequireLogin>
          }
        />
        <Route
          path="/profile"
          element={
            <RequireLogin>
              <ProfilePage />
            </RequireLogin>
          }
        />
        <Route
          path="/sources"
          element={
            <RequireLogin>
              <SourcesPage />
            </RequireLogin>
          }
        />
        <Route
          path="/skills"
          element={
            <RequireLogin>
              <SkillsPage />
            </RequireLogin>
          }
        />
        <Route
          path="/matches"
          element={
            <RequireLogin>
              <MatchesPage />
            </RequireLogin>
          }
        />
        <Route
          path="/matches/:opportunityId"
          element={
            <RequireLogin>
              <MatchPage />
            </RequireLogin>
          }
        />
        <Route
          path="/report"
          element={
            <RequireLogin>
              <ReportPage />
            </RequireLogin>
          }
        />
        <Route
          path="/runs/:runId"
          element={
            <RequireLogin>
              <RunPage />
            </RequireLogin>
          }
        />
        <Route
          path="/login"
          element={
            <AnonymousOnly>
              <LoginPage />
            </AnonymousOnly>
          }
        />
        <Route
          path="/signup"
          element={
            <AnonymousOnly>
              <SignUpPage />
            </AnonymousOnly>
          }
        />
        <Route path="/health" element={<HealthPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AuthProvider>
  );
}
