/**
 * The printable part of the report (M8.4): the student's skills, then each of the best
 * matches with its gaps and next steps. Used by pages/ReportPage.tsx.
 *
 * - Skills come from GET /skills (hidden and disputed ones left out), grouped by status
 *   (as shown to the student: skills/shownStatus.ts), strongest first, with names in the interface language.
 * - Sentences written by the agents (headline, project idea, how to show it) are in the
 *   run's language: `lang` is set and `dir="auto"`, so they read right in any interface.
 * - Resource links come from SkillGraph's checked list. On paper, each link's address is
 *   printed after it (index.css, `@media print`); `dir="auto"` keeps a Latin title and
 *   its address in reading order inside the Arabic page.
 * - Posting titles and the posting's words stay as written (`<bdi>`, `lang`).
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import type { Report, ReportMatch } from "../api/report";
import { listSkills, type Skill } from "../api/skills";
import { useSkillNames } from "../i18n/skillNames";
import { safeHttpUrl } from "../links/safeUrl";
import { SHOWN_STATUSES, shownStatus } from "../skills/shownStatus";

function SkillsSection() {
  const { t } = useTranslation();
  const { list } = useSkillNames();
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    let active = true;
    listSkills()
      .then((loaded) => active && setSkills(loaded))
      .catch((error: unknown) => active && setFailure(errorKey(error)));
    return () => {
      active = false;
    };
  }, []);

  const shown = (skills ?? []).filter((s) => !s.hidden && !s.disputed);
  return (
    <section className="card entry-section" aria-labelledby="report-skills">
      <h2 id="report-skills">{t("report.skills.title")}</h2>
      {failure && (
        <p className="form-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!skills && !failure && <p className="loading" role="status">{t("report.skills.loading")}</p>}
      {skills && shown.length === 0 && <p className="empty-state">{t("report.skills.empty")}</p>}
      {SHOWN_STATUSES.map((status) => {
        const group = shown.filter((s) => shownStatus(s) === status);
        if (group.length === 0) return null;
        return (
          <p key={status}>
            <strong>
              {t(`report.skills.status.${status}`, { count: group.length })}
            </strong>{" "}
            {list(group)}
          </p>
        );
      })}
    </section>
  );
}

function MatchBlock({
  match,
  language,
}: {
  match: ReportMatch;
  language: string;
}) {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  const o = match.opportunity;
  const headingId = `report-match-${o.id}`;
  return (
    <article className="card report-match" aria-labelledby={headingId}>
      <h3 id={headingId}>
        <bdi lang={o.language}>{o.title}</bdi>
      </h3>
      <p className="dates">
        <bdi>{o.organization}</bdi>
        {o.location && (
          <>
            {" · "}
            <bdi>{o.location}</bdi>
          </>
        )}
      </p>
      <p>
        <span className={`match-category match-${match.category}`}>
          {t(`matches.category.${match.category}`)}
        </span>
        {match.self_described_only && (
          <>
            {" "}
            <span className="badge">{t("matches.self_described_only")}</span>
          </>
        )}
      </p>
      {match.headline && (
        <p lang={language} dir="auto">
          {match.headline}
        </p>
      )}

      <h4>{t("report.gaps.title")}</h4>
      {match.gaps.length === 0 ? (
        <p>{t("report.gaps.none")}</p>
      ) : (
        <ul className="entries">
          {match.gaps.map((gap) => (
            <li key={gap.skill_id} className="entry">
              <span>
                <strong>{name(gap)}</strong>
                {` · ${t(`report.gaps.kind.${gap.kind}`)}`}
                {gap.importance === "nice_to_have" &&
                  ` · ${t("matches.nice_to_have")}`}
              </span>
            </li>
          ))}
        </ul>
      )}

      {match.recommendations.length > 0 && (
        <>
          <h4>{t("report.next_steps.title")}</h4>
          <ol className="report-steps">
            {match.recommendations.map((rec) => (
              <li key={rec.skill_id}>
                <strong>{name(rec)}</strong>
                {rec.project_idea && (
                  <p lang={language} dir="auto">
                    {rec.project_idea}
                  </p>
                )}
                {rec.how_to_show && (
                  <p lang={language} dir="auto">
                    {rec.how_to_show}
                  </p>
                )}
                {rec.written_by === "rules" && (
                  <p className="dates">{t("report.next_steps.rules")}</p>
                )}
                {rec.resources.length > 0 && (
                  <ul className="report-resources">
                    {rec.resources.map((r) => (
                      <li key={r.id}>
                        <a
                          href={safeHttpUrl(r.url)}
                          target="_blank"
                          rel="noreferrer"
                          lang={r.language}
                          dir="auto"
                        >
                          <bdi>{r.title}</bdi>
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
                {rec.self_test_id && (
                  <p className="no-print">
                    <Link
                      to={`/skills/${encodeURIComponent(rec.skill_id)}/self-test`}
                      state={{ name: name(rec) }}
                    >
                      {t("report.next_steps.self_test")}
                    </Link>
                  </p>
                )}
              </li>
            ))}
          </ol>
        </>
      )}
      <p className="no-print">
        <Link to={`/matches/${encodeURIComponent(o.id)}`}>
          {t("report.see_match")}
        </Link>
      </p>
    </article>
  );
}

export function ReportBody({ report }: { report: Report }) {
  const { t } = useTranslation();
  // Postings were compared, yet no match is left: they were cleared with the user's GitHub
  // data (backend run_privacy.py), or the postings are gone. Not "nothing to compare".
  const emptyKey =
    report.postings_considered > 0 ? "report.matches.removed" : "report.matches.empty";
  return (
    <>
      <SkillsSection />
      <section className="card entry-section" aria-labelledby="report-matches">
        <h2 id="report-matches">{t("report.matches.title")}</h2>
        <p className="dates">
          {t("report.matches.considered", {
            count: report.postings_considered,
          })}
        </p>
        {report.matches.length === 0 && <p className="empty-state">{t(emptyKey)}</p>}
        {report.matches.map((match) => (
          <MatchBlock
            key={match.opportunity.id}
            match={match}
            language={report.language}
          />
        ))}
      </section>
    </>
  );
}
