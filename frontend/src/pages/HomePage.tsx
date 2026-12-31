/**
 * The dashboard (/), the first page after logging in (M3.8).
 *
 * Four sections, in a grid that becomes one column on a narrow screen:
 * - Skills, Opportunities, Gaps and next steps: summaries of the skills, the best matches
 *   and the latest report's next steps (components/DashboardSections.tsx, M8.4);
 * - Your skill graph: a small picture of it (components/GraphPreview.tsx, M20.3);
 * - Recent activity: the latest sources added (`GET /sources`), or a prompt to add a CV
 *   or GitHub when there are none yet;
 * - Recent profile updates (M12.8): the latest skill changes and why, linking to /history.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { getHistory, type ProfileChange } from "../api/history";
import { listSources, type SourceSummary } from "../api/sources";
import { useAuth } from "../auth/context";
import {
  MatchesCard,
  NextCommitCard,
  NextStepsCard,
  SkillsCard,
} from "../components/DashboardSections";
import { EmailNotice } from "../components/EmailNotice";
import { GraphPreview } from "../components/GraphPreview";
import { ProfileChanges } from "../components/ProfileChanges";
import { formatDate } from "../i18n/format";
import { DEFAULT_LANGUAGE, LANGUAGE_CODES } from "../i18n/languages";

const RECENT = 5;

function RecentActivity() {
  const { t, i18n } = useTranslation();
  const [sources, setSources] = useState<SourceSummary[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const language =
    LANGUAGE_CODES.find((code) => code === i18n.resolvedLanguage) ??
    DEFAULT_LANGUAGE;

  useEffect(() => {
    let active = true;
    listSources()
      .then((loaded) => active && setSources(loaded.slice(0, RECENT)))
      .catch((error: unknown) => active && setFailure(errorKey(error)));
    return () => {
      active = false;
    };
  }, []);

  if (failure) {
    return (
      <p className="alert alert-error" role="alert">
        {t(failure)}
      </p>
    );
  }
  if (!sources) return <p className="loading" role="status">{t("sources.list.loading")}</p>;
  if (sources.length === 0) {
    return (
      <p>
        {t("dashboard.activity.empty")}{" "}
        <Link to="/sources">{t("dashboard.activity.start")}</Link>
      </p>
    );
  }
  return (
    <>
      <ul className="entries">
        {sources.map((source) => (
          <li key={source.id} className="entry">
            <span dir="auto">{source.title}</span>
            <span className="dates">
              {t(`sources.kind.${source.kind}`)} ·{" "}
              {formatDate(new Date(source.created_at), language, {
                dateStyle: "medium",
              })}
            </span>
          </li>
        ))}
      </ul>
      <p>
        <Link to="/sources">{t("dashboard.activity.all")}</Link>
      </p>
    </>
  );
}

function RecentUpdates() {
  const { t } = useTranslation();
  const [changes, setChanges] = useState<ProfileChange[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    let active = true;
    getHistory(1, RECENT)
      .then((loaded) => active && setChanges(loaded.items))
      .catch((error: unknown) => active && setFailure(errorKey(error)));
    return () => {
      active = false;
    };
  }, []);

  if (failure) return <p className="alert alert-error" role="alert">{t(failure)}</p>;
  if (!changes) return <p className="loading" role="status">{t("history.loading")}</p>;
  if (changes.length === 0) return <p>{t("history.empty")}</p>;
  return (
    <>
      <ProfileChanges changes={changes} />
      <p>
        <Link to="/history">{t("history.all")}</Link>
      </p>
    </>
  );
}

export function HomePage() {
  const { t } = useTranslation();
  const { state } = useAuth();
  const email = state.status === "logged-in" ? state.user.email : "";

  return (
    <main className="dashboard">
      <h1>{t("dashboard.title")}</h1>
      <EmailNotice />
      <p>
        {/* <bdi>: a Latin email inside an Arabic sentence keeps its own direction. */}
        {t("home.logged_in_as")} <bdi>{email}</bdi>
      </p>
      <div className="dashboard-grid">
        <SkillsCard />
        <GraphPreview />
        <MatchesCard />
        <NextStepsCard />
        <NextCommitCard />
        <section className="card" aria-labelledby="dash-activity">
          <h2 id="dash-activity">{t("dashboard.activity.title")}</h2>
          <RecentActivity />
        </section>
        <section className="card" aria-labelledby="dash-updates">
          <h2 id="dash-updates">{t("history.recent")}</h2>
          <RecentUpdates />
        </section>
      </div>
    </main>
  );
}
