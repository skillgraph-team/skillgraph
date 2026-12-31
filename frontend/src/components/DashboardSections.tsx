/**
 * The dashboard's four summary cards (M8.4, replacing M3.8's placeholders; M19.1). Each loads
 * its own data, so one failing doesn't hide the others:
 * - `SkillsCard`: how many skills (hidden and disputed left out) and the strongest few
 *   (GET /skills gives them strongest first), with a link to the skills.
 * - `MatchesCard`: the best few matches (GET /matches, strongest first), with a link to
 *   all of them.
 * - `NextStepsCard`: from the latest report (GET /report), the best match's first next
 *   steps; while it runs, that it's running; if never run, a link to start it.
 * - `NextCommitCard` (GET /next-commit, M19.1): one small change to a repository the student
 *   has and how many good matches it helps with; or why there is none, with a link.
 */
import { type CSSProperties, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { ApiError } from "../api/client";
import { type ErrorKey, errorKey } from "../api/errors";
import { listMatches, type MatchSummary } from "../api/matches";
import { getNextCommit, type NextCommit, type NoSuggestion } from "../api/nextCommit";
import { getReport, type ReportView } from "../api/report";
import { listSkills, type Skill } from "../api/skills";
import { useSkillNames } from "../i18n/skillNames";
import { safeHttpUrl } from "../links/safeUrl";
import { shownStatus } from "../skills/shownStatus";

const TOP = 3;
const TOP_SKILLS = 5;

/** Loads once; `null` while loading. A 404 gives `"none"` (used for the report). */
function useLoad<T>(load: () => Promise<T>) {
  const [data, setData] = useState<T | "none" | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  useEffect(() => {
    let active = true;
    load()
      .then((loaded) => active && setData(loaded))
      .catch((error: unknown) => {
        if (!active) return;
        if (error instanceof ApiError && error.code === "not_found")
          setData("none");
        else setFailure(errorKey(error));
      });
    return () => {
      active = false;
    };
  }, [load]);
  return { data, failure };
}

function Card({
  id,
  title,
  failure,
  children,
}: {
  id: string;
  title: string;
  failure: ErrorKey | null;
  children: React.ReactNode;
}) {
  const { t } = useTranslation();
  return (
    <section className="card" aria-labelledby={`dash-${id}`}>
      <h2 id={`dash-${id}`}>{title}</h2>
      {failure ? (
        <p className="form-error" role="alert">
          {t(failure)}
        </p>
      ) : (
        children
      )}
    </section>
  );
}

export function SkillsCard() {
  const { t } = useTranslation();
  const { list } = useSkillNames();
  const { data, failure } = useLoad<Skill[]>(listSkills);
  const skills =
    data && data !== "none" ? data.filter((s) => !s.hidden && !s.disputed) : [];
  // Not the skills only the student describes (D-050).
  const backed = skills.filter((s) =>
    ["demonstrated", "assessed"].includes(shownStatus(s)),
  ).length;
  return (
    <Card id="skills" title={t("dashboard.skills.title")} failure={failure}>
      {data === null && <p className="loading" role="status">{t("dashboard.loading")}</p>}
      {data !== null && skills.length === 0 && (
        <p>
          {t("dashboard.skills.empty")}{" "}
          <Link to="/sources">{t("dashboard.activity.start")}</Link>
        </p>
      )}
      {skills.length > 0 && (
        <>
          <p className="figure">{t("dashboard.skills.count", { count: skills.length })}</p>
          {/* The share backed by the student's own work, as a bar (D-047); the line below
              says the same in words, so the bar is hidden from screen readers. */}
          <div className="meter" aria-hidden="true">
            <span style={{ "--fraction": backed / skills.length } as CSSProperties} />
          </div>
          <p className="hint">{t("dashboard.skills.backed", { count: backed })}</p>
          <p>{list(skills.slice(0, TOP_SKILLS))}</p>
          <p>
            <Link to="/skills">{t("dashboard.skills.all")}</Link>
          </p>
        </>
      )}
    </Card>
  );
}

export function MatchesCard() {
  const { t } = useTranslation();
  const { data, failure } = useLoad<MatchSummary[]>(listMatches);
  const matches = data && data !== "none" ? data.slice(0, TOP) : [];
  return (
    <Card
      id="opportunities"
      title={t("dashboard.opportunities.title")}
      failure={failure}
    >
      {data === null && <p className="loading" role="status">{t("dashboard.loading")}</p>}
      {data !== null && matches.length === 0 && (
        <p>
          {t("dashboard.opportunities.empty")}{" "}
          <Link to="/matches">{t("dashboard.opportunities.go")}</Link>
        </p>
      )}
      {matches.length > 0 && (
        <>
          <ul className="entries">
            {matches.map((m) => (
              <li key={m.opportunity.id} className="entry">
                <Link to={`/matches/${encodeURIComponent(m.opportunity.id)}`}>
                  <bdi>{m.opportunity.title}</bdi>
                </Link>
                <span className={`match-category match-${m.category}`}>
                  {t(`matches.category.${m.category}`)}
                </span>
              </li>
            ))}
          </ul>
          <p>
            <Link to="/matches">{t("dashboard.opportunities.all")}</Link>
          </p>
        </>
      )}
    </Card>
  );
}

export function NextStepsCard() {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  const { data, failure } = useLoad<ReportView>(getReport);
  const report = data && data !== "none" ? data.report : null;
  const best = report?.matches.find((m) => m.recommendations.length > 0);
  return (
    <Card id="gaps" title={t("dashboard.gaps.title")} failure={failure}>
      {data === null && <p className="loading" role="status">{t("dashboard.loading")}</p>}
      {data === "none" && <p>{t("dashboard.gaps.never")}</p>}
      {data && data !== "none" && data.run.status === "running" && (
        <p>{t("dashboard.gaps.running")}</p>
      )}
      {data && data !== "none" && data.run.status !== "running" && !best && (
        <p>{t("dashboard.gaps.none")}</p>
      )}
      {best && (
        <>
          <p>
            {t("dashboard.gaps.for")} <bdi>{best.opportunity.title}</bdi>
          </p>
          <ul className="entries">
            {best.recommendations.slice(0, TOP).map((rec) => (
              <li key={rec.skill_id} className="entry">
                <strong>{name(rec)}</strong>
                {rec.project_idea && (
                  <span lang={report?.language} dir="auto">
                    {rec.project_idea}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {data !== null && (
        <p>
          <Link to="/report">{t("dashboard.gaps.open")}</Link>
        </p>
      )}
    </Card>
  );
}

/** Where to go when there is nothing to suggest. */
const NO_SUGGESTION_LINK: Record<NoSuggestion, "sources" | "skills" | "matches"> = {
  no_repos: "sources",
  repos_not_read: "skills",
  no_matches: "matches",
  no_good_matches: "matches",
  nothing: "matches",
};

export function NextCommitCard() {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  const { data, failure } = useLoad<NextCommit>(getNextCommit);
  const found = data && data !== "none" ? data.suggestion : null;
  const reason = data && data !== "none" ? data.reason : null;
  return (
    <Card id="next-commit" title={t("next_commit.title")} failure={failure}>
      {data === null && <p className="loading" role="status">{t("next_commit.loading")}</p>}
      {reason && (
        <>
          <p>{t(`next_commit.none.${reason}`)}</p>
          <p>
            <Link to={`/${NO_SUGGESTION_LINK[reason]}`}>
              {t(`next_commit.go.${NO_SUGGESTION_LINK[reason]}`)}
            </Link>
          </p>
        </>
      )}
      {found && (
        <>
          <p>
            <strong>
              {t(`next_commit.change.${found.change}`, { skill: name(found.skill) })}
            </strong>
          </p>
          <p>
            {t("next_commit.in_repo")}{" "}
            <a href={safeHttpUrl(found.repo.url)} target="_blank" rel="noreferrer">
              <bdi>{found.repo.name}</bdi>
            </a>
          </p>
          <p>{t("next_commit.helps", { helps: found.helps, matches: found.matches })}</p>
          <ul className="entries">
            {found.examples.map((posting) => (
              <li key={posting.id} className="entry">
                <Link to={`/matches/${encodeURIComponent(posting.id)}`}>
                  <bdi>{posting.title}</bdi>
                </Link>
              </li>
            ))}
          </ul>
          {found.required > 0 && (
            <p className="hint">{t("next_commit.required", { count: found.required })}</p>
          )}
          <p className="hint">{t(`next_commit.counts.${found.change}`)}</p>
          <p className="hint">{t("next_commit.after")}</p>
        </>
      )}
    </Card>
  );
}
