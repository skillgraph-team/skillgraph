/**
 * The app's frame and its pages.
 *
 * /        home, logged-in users only (anonymous visitors go to /login)
 * /profile the user's profile, lists and password (logged-in users only)
 * /sources CV upload, GitHub import, and the list of sources (logged-in users only)
 * /skills  the user's skills, each with its evidence (logged-in users only)
 * /skills/:skillId/self-test  a skill's quiz, taken alone as practice (logged-in users only)
 * /skills/:skillId/task  a skill's practical task, checked on GitHub (logged-in users only)
 * /matches the postings, each with its match category (logged-in users only)
 * /matches/:opportunityId  one match: skills, evidence and explanation (logged-in users only)
 * /runs/:runId  one agent run, step by step (logged-in users only)
 * /report  the printable report: skills, best matches, gaps, next steps (logged-in users only)
 * /privacy  sharing with employers and who viewed the profile (logged-in users only, M14.7)
 * /contact-requests  employers' contact requests, to accept or decline (logged-in, M14.7)
 * /organizations/:orgId/candidates[/:code], /compare, /contacts  a verified employer's
 *          candidate search, card, comparison and sent contact requests (M14.6)
 * /login   log in       /signup  sign up      (logged-in users are sent on)
 * /health  whether the backend and database work (anyone)
 * /style-guide  every shared component (M10.7), in development only (`npm run dev`)
 *
 * The router itself (BrowserRouter) is added in main.tsx, so tests can use a MemoryRouter.
 */
import { useTranslation } from "react-i18next";
import { Link, Navigate, Route, Routes } from "react-router";

import { AuthProvider } from "./auth/AuthProvider";
import { AnonymousOnly, LoggedInOr, RequireLogin } from "./auth/guards";
import { AccountMenu } from "./components/AccountMenu";
import { LanguageSwitcher } from "./components/LanguageSwitcher";
import { HealthPage } from "./pages/HealthPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { MatchesPage } from "./pages/MatchesPage";
import { MatchPage } from "./pages/MatchPage";
import { PracticalTaskPage } from "./pages/PracticalTaskPage";
import { PrivacyPage } from "./pages/PrivacyPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ReportPage } from "./pages/ReportPage";
import { RunPage } from "./pages/RunPage";
import { SignUpPage } from "./pages/SignUpPage";
import { SelfTestPage } from "./pages/SelfTestPage";
import { InstitutionDashboardPage } from "./pages/InstitutionDashboardPage";
import { LandingPage } from "./pages/LandingPage";
import { ModerationPage } from "./pages/ModerationPage";
import { CandidatePage } from "./pages/CandidatePage";
import { CandidateSearchPage } from "./pages/CandidateSearchPage";
import { ComparePage } from "./pages/ComparePage";
import { ContactRequestsPage } from "./pages/ContactRequestsPage";
import { SentRequestsPage } from "./pages/SentRequestsPage";
import { NotificationsPage } from "./pages/NotificationsPage";
import { PlanPage } from "./pages/PlanPage";
import { HistoryPage } from "./pages/HistoryPage";
import { OrganizationPostingsPage } from "./pages/OrganizationPostingsPage";
import { OrganizationsPage } from "./pages/OrganizationsPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { SearchPage } from "./pages/SearchPage";
import { SkillGraphPage } from "./pages/SkillGraphPage";
import { SkillsPage } from "./pages/SkillsPage";
import { UnsubscribePage } from "./pages/UnsubscribePage";
import { VerifyEmailPage } from "./pages/VerifyEmailPage";
import { WelcomePage } from "./pages/WelcomePage";
import { SourcesPage } from "./pages/SourcesPage";
import { StyleGuidePage } from "./pages/StyleGuidePage";

export function App() {
  const { t } = useTranslation();
  return (
    <AuthProvider>
      <a className="skip-link" href="#content">
        {t("nav.skip")}
      </a>
      <header className="app-header">
        <Link className="brand" to="/">
          {t("app.name")}
        </Link>
        <AccountMenu />
        <LanguageSwitcher />
      </header>
      <div id="content" tabIndex={-1}>
      <Routes>
        <Route
          path="/"
          element={
            <LoggedInOr anonymous={<LandingPage />}>
              <HomePage />
            </LoggedInOr>
          }
        />
        <Route
          path="/welcome"
          element={
            <RequireLogin>
              <WelcomePage />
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
          path="/skills/graph"
          element={
            <RequireLogin>
              <SkillGraphPage />
            </RequireLogin>
          }
        />
        <Route
          path="/skills/:skillId/self-test"
          element={
            <RequireLogin>
              <SelfTestPage />
            </RequireLogin>
          }
        />
        <Route
          path="/skills/:skillId/task"
          element={
            <RequireLogin>
              <PracticalTaskPage />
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
          path="/opportunities/search"
          element={
            <RequireLogin>
              <SearchPage />
            </RequireLogin>
          }
        />
        <Route
          path="/privacy"
          element={
            <RequireLogin>
              <PrivacyPage />
            </RequireLogin>
          }
        />
        <Route
          path="/contact-requests"
          element={
            <RequireLogin>
              <ContactRequestsPage />
            </RequireLogin>
          }
        />
        <Route
          path="/organizations"
          element={
            <RequireLogin>
              <OrganizationsPage />
            </RequireLogin>
          }
        />
        <Route
          path="/organizations/:orgId/dashboard"
          element={
            <RequireLogin>
              <InstitutionDashboardPage />
            </RequireLogin>
          }
        />
        <Route
          path="/organizations/:orgId/candidates"
          element={
            <RequireLogin>
              <CandidateSearchPage />
            </RequireLogin>
          }
        />
        <Route
          path="/organizations/:orgId/candidates/:code"
          element={
            <RequireLogin>
              <CandidatePage />
            </RequireLogin>
          }
        />
        <Route
          path="/organizations/:orgId/compare"
          element={
            <RequireLogin>
              <ComparePage />
            </RequireLogin>
          }
        />
        <Route
          path="/organizations/:orgId/contacts"
          element={
            <RequireLogin>
              <SentRequestsPage />
            </RequireLogin>
          }
        />
        <Route
          path="/organizations/:orgId/postings"
          element={
            <RequireLogin>
              <OrganizationPostingsPage />
            </RequireLogin>
          }
        />
        <Route
          path="/moderation"
          element={
            <RequireLogin>
              <ModerationPage />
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
            <AnonymousOnly then="/welcome">
              <SignUpPage />
            </AnonymousOnly>
          }
        />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/unsubscribe" element={<UnsubscribePage />} />
        <Route
          path="/history"
          element={
            <RequireLogin>
              <HistoryPage />
            </RequireLogin>
          }
        />
        <Route
          path="/plan"
          element={
            <RequireLogin>
              <PlanPage />
            </RequireLogin>
          }
        />
        <Route
          path="/notifications"
          element={
            <RequireLogin>
              <NotificationsPage />
            </RequireLogin>
          }
        />
        <Route path="/health" element={<HealthPage />} />
        {import.meta.env.DEV && <Route path="/style-guide" element={<StyleGuidePage />} />}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </div>
    </AuthProvider>
  );
}
