/**
 * Institution dashboard (/organizations/:orgId/dashboard; M15.5): figures about an
 * institution's linked students (M15.3), training suggestions (M15.4) and its invite
 * codes (M15.2). Members of a verified university or training center; the backend
 * refuses anyone else.
 *
 * - **Filters** (group, up to 5 postings) live in the page address (`?cohort=…&posting=…`),
 *   so a view can be shared and Back works; **Show** writes them, which reloads the figures.
 * - A group under 10 students shows only that it's too small. Otherwise: the number of
 *   students (or "too few students" when it would reveal a smaller group), the skills
 *   chart and table, and each posting's gaps. Every hidden count reads "too few students".
 * - **Export:** CSV built from the figures on screen (analytics/exportCsv.ts), and the
 *   browser's print dialog for PDF (print styles hide the filters and buttons).
 */
import { type FormEvent, useCallback, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { type Analytics, type Cohort, getAnalytics, listCohorts } from "../api/institutions";
import { NO_FILTERS, type SearchItem, allOpportunities } from "../api/opportunities";
import { getOrganization, type Organization } from "../api/organizations";
import { analyticsCsv, download } from "../analytics/exportCsv";
import { GapsTable, SkillsTable } from "../components/AnalyticsTables";
import { CohortCodes } from "../components/CohortCodes";
import { SkillStatusChart } from "../components/SkillStatusChart";
import { TrainingSuggestions } from "../components/TrainingSuggestions";
import { useInterfaceLanguage } from "../i18n/skillNames";

const MAX_POSTINGS = 5;

function Filters(props: {
  cohorts: Cohort[];
  postings: SearchItem[];
  cohort: string;
  chosen: string[];
  onShow(cohort: string, postings: string[]): void;
}) {
  const { t } = useTranslation();
  const id = useId();
  const [cohort, setCohort] = useState(props.cohort);
  const [chosen, setChosen] = useState<string[]>(props.chosen);

  function toggle(postingId: string) {
    setChosen((current) =>
      current.includes(postingId)
        ? current.filter((p) => p !== postingId)
        : current.length < MAX_POSTINGS
          ? [...current, postingId]
          : current,
    );
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    props.onShow(cohort, chosen);
  }

  return (
    <form className="card stack no-print" aria-label={t("institution_dashboard.filters")} onSubmit={submit}>
      <div className="field">
        <label htmlFor={`${id}-cohort`}>{t("institution_dashboard.cohort")}</label>
        <select id={`${id}-cohort`} value={cohort} onChange={(e) => setCohort(e.target.value)}>
          <option value="">{t("institution_dashboard.all_cohorts")}</option>
          {props.cohorts.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>
      </div>
      <fieldset>
        <legend>{t("institution_dashboard.postings")}</legend>
        {props.postings.map((p) => (
          <label key={p.id} className="checkbox">
            <input
              type="checkbox"
              checked={chosen.includes(p.id)}
              disabled={!chosen.includes(p.id) && chosen.length >= MAX_POSTINGS}
              onChange={() => toggle(p.id)}
            />
            <bdi>{p.title}</bdi> · <bdi>{p.organization}</bdi>
          </label>
        ))}
      </fieldset>
      <div className="buttons">
        <button className="primary" type="submit">{t("institution_dashboard.show")}</button>
      </div>
    </form>
  );
}

export function InstitutionDashboardPage() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const { orgId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [cohorts, setCohorts] = useState<Cohort[]>([]);
  const [postings, setPostings] = useState<SearchItem[]>([]);
  const [figures, setFigures] = useState<Analytics | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const cohort = params.get("cohort") ?? "";
  const chosen = params.getAll("posting");
  const key = params.toString();

  useEffect(() => {
    Promise.all([getOrganization(orgId), listCohorts(orgId), allOpportunities(NO_FILTERS)])
      .then(([org, list, found]) => {
        setOrganization(org);
        setCohorts(list);
        setPostings(found);
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [orgId]);

  const load = useCallback(() => {
    const current = new URLSearchParams(key);
    getAnalytics(orgId, current.get("cohort"), current.getAll("posting"))
      .then((result) => {
        setFigures(result);
        setFailure(null);
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [orgId, key]);

  useEffect(load, [load]);

  function show(nextCohort: string, nextPostings: string[]) {
    const next = new URLSearchParams();
    if (nextCohort) next.set("cohort", nextCohort);
    for (const p of nextPostings) next.append("posting", p);
    setParams(next);
  }

  function exportCsv() {
    if (!figures) return;
    const text = analyticsCsv(figures, language, {
      tooFew: t("institution_dashboard.too_few"),
      headers: {
        skills: [t("institution_dashboard.skill"), t("institution_dashboard.total"), t("skills.group.claimed"),
                 t("skills.group.demonstrated"), t("skills.group.assessed")],
        gaps: [t("institution_dashboard.posting"), t("institution_dashboard.skill"), t("institution_dashboard.matched"),
               t("institution_dashboard.to_strengthen"), t("institution_dashboard.missing")],
      },
    });
    download("skillgraph-dashboard.csv", text);
  }

  return (
    <main className="dashboard-page">
      <p className="no-print">
        <Link to="/organizations">{t("institution_dashboard.back")}</Link>
      </p>
      {organization && <h1><bdi>{t("institution_dashboard.title", { name: organization.name })}</bdi></h1>}
      <p>{t("institution_dashboard.intro")}</p>
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      <Filters key={key} cohorts={cohorts} postings={postings} cohort={cohort} chosen={chosen} onShow={show} />
      {figures?.withheld && <p className="alert alert-info">{t("institution_dashboard.withheld")}</p>}
      {figures && !figures.withheld && (
        <>
          <p className="dashboard-total">
            {figures.students === null
              ? t("institution_dashboard.too_few")
              : t("institution_dashboard.students", { count: figures.students })}
          </p>
          <div className="buttons no-print">
            <button type="button" onClick={exportCsv}>{t("institution_dashboard.export_csv")}</button>
            <button type="button" onClick={() => window.print()}>{t("institution_dashboard.export_pdf")}</button>
          </div>
          {figures.skills.length === 0 ? (
            <p className="empty-state">{t("institution_dashboard.no_skills")}</p>
          ) : (
            <section className="card stack">
              <SkillStatusChart rows={figures.skills} />
              <SkillsTable rows={figures.skills} />
            </section>
          )}
          {figures.gaps.map((posting) => (
            <section key={posting.posting_id} className="card">
              <GapsTable posting={posting} />
            </section>
          ))}
          <TrainingSuggestions
            // A new group or postings: start again, so old suggestions aren't shown for them.
            key={`${cohort}|${chosen.join(",")}`}
            orgId={orgId}
            cohortId={cohort || null}
            postingIds={chosen}
          />
        </>
      )}
      <CohortCodes orgId={orgId} cohorts={cohorts} onCreated={(c) => setCohorts((list) => [c, ...list])} />
    </main>
  );
}
