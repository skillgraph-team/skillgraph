/**
 * Run screen (/runs/:runId, logged-in users only): one agent run step by step. The
 * summary says how it ended and why, with its counters; the timeline lists every step
 * (components/RunTimeline.tsx). Another user's run, or an unknown id, shows "not found".
 * While a run is `running`, the page asks again every `REFRESH_MS`, so the timeline fills
 * in as steps end (M6.5). A "build_profile" run that ended shows what changed since the
 * last build, and a link to the skills; a "match_opportunity" run that succeeded links to
 * the match (M7.7). One that succeeded but kept no result says why (M18.4). There is no list of runs yet.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { codeKey, type ErrorKey, errorKey } from "../api/errors";
import {
  getRun,
  type MatchRunResult,
  type ProfileChanges,
  type Run,
} from "../api/runs";
import { listSkills, type Skill } from "../api/skills";
import { RunTimeline } from "../components/RunTimeline";
import { formatDate, formatNumber } from "../i18n/format";
import { DEFAULT_LANGUAGE, LANGUAGE_CODES } from "../i18n/languages";
import { useInterfaceLanguage, useSkillNames } from "../i18n/skillNames";

const REFRESH_MS = 2000;
const WORKFLOWS = [
  "build_profile",
  "find_internships",
  "match_opportunity",
] as const;
type KnownWorkflow = (typeof WORKFLOWS)[number];

interface Loaded {
  id: string;
  run?: Run;
  failure?: ErrorKey;
}

function isKnownWorkflow(workflow: string): workflow is KnownWorkflow {
  return (WORKFLOWS as readonly string[]).includes(workflow);
}

export function RunPage() {
  const { t, i18n } = useTranslation();
  const { runId = "" } = useParams();
  // What was loaded, and for which id: after a move to another run, the old one isn't shown.
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const current = loaded?.id === runId ? loaded : null;
  const run = current?.run ?? null;
  const failure = current?.failure ?? null;
  const language =
    LANGUAGE_CODES.find((code) => code === i18n.resolvedLanguage) ??
    DEFAULT_LANGUAGE;

  useEffect(() => {
    let active = true; // an answer for a run we've left is dropped
    getRun(runId)
      .then((answer) => active && setLoaded({ id: runId, run: answer }))
      .catch((error: unknown) => active && setLoaded({ id: runId, failure: errorKey(error) }));
    return () => {
      active = false;
    };
  }, [runId]);

  // Follow a running run: ask again a moment after each answer, until it has ended. A
  // failed check keeps the run on screen (with the error) and tries again: a moment
  // without the backend mustn't wipe what was already shown.
  const running = run?.status === "running";
  useEffect(() => {
    if (!running) return;
    let active = true;
    const timer = setTimeout(() => {
      getRun(runId)
        .then((answer) => active && setLoaded({ id: runId, run: answer }))
        .catch(
          (error: unknown) =>
            active && setLoaded((last) => ({ id: runId, run: last?.run, failure: errorKey(error) })),
        );
    }, REFRESH_MS);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [running, loaded, runId]);

  const when = (iso: string) =>
    formatDate(new Date(iso), language, {
      dateStyle: "medium",
      timeStyle: "medium",
    });
  const number = (value: number) => formatNumber(value, language);

  return (
    <main className="run-page">
      <h1>{t("runs.title")}</h1>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!run && !failure && <p className="loading" role="status">{t("runs.loading")}</p>}
      {run && (
        <>
          <section className="card entry-section" aria-labelledby="section-summary">
            <h2 id="section-summary">{t("runs.summary.title")}</h2>
            <dl className="run-summary">
              <dt>{t("runs.summary.workflow")}</dt>
              <dd>
                {isKnownWorkflow(run.workflow) ? (
                  t(`runs.workflow.${run.workflow}`)
                ) : (
                  <code dir="ltr">{run.workflow}</code>
                )}
              </dd>
              <dt>{t("runs.summary.system")}</dt>
              <dd>{t(`runs.system.${run.system}`)}</dd>
              <dt>{t("runs.summary.status")}</dt>
              <dd className={`run-status ${run.status}`}>
                {t(`runs.status.${run.status}`)}
              </dd>
              {run.error && (
                <>
                  <dt>{t("runs.summary.why")}</dt>
                  <dd>
                    <div>{t(codeKey(run.error.code))}</div>
                    {run.error.step && (
                      <div>
                        {t("runs.failed_step", { step: run.error.step })}
                      </div>
                    )}
                    {run.error.steps.length > 0 && (
                      <div>
                        {t("runs.optional_failed", {
                          steps: new Intl.ListFormat(language, {
                            type: "conjunction",
                          }).format(run.error.steps),
                        })}
                      </div>
                    )}
                  </dd>
                </>
              )}
              <dt>{t("runs.summary.started")}</dt>
              <dd>{when(run.started_at)}</dd>
              <dt>{t("runs.summary.finished")}</dt>
              <dd>
                {run.finished_at
                  ? when(run.finished_at)
                  : t("runs.summary.not_finished")}
              </dd>
              <dt>{t("runs.summary.llm_calls")}</dt>
              <dd>{number(run.llm_calls)}</dd>
              <dt>{t("runs.summary.tokens")}</dt>
              <dd>{`${number(run.tokens_in)} / ${number(run.tokens_out)}`}</dd>
            </dl>
          </section>
          {run.status === "succeeded" && !run.result && (
            <p className="alert alert-info">{t("runs.no_result")}</p>
          )}
          {run.workflow === "build_profile" && run.result && (
            <Changes changes={run.result as ProfileChanges} />
          )}
          {run.workflow === "match_opportunity" && run.result && (
            <p>
              <Link
                to={`/matches/${encodeURIComponent((run.result as MatchRunResult).opportunity_id)}`}
              >
                {t("runs.see_match")}
              </Link>
            </p>
          )}
          <section className="card entry-section" aria-labelledby="section-timeline">
            <h2 id="section-timeline">{t("runs.timeline.title")}</h2>
            <RunTimeline
              entries={run.timeline}
              language={language}
              done={run.status === "succeeded" && run.result !== null}
            />
          </section>
        </>
      )}
    </main>
  );
}

/**
 * What a "build_profile" run changed, and a link to the skills. The run stores skill ids;
 * the names in the interface language come from the profile's skills (GET /skills). A
 * removed skill is no longer there, so it keeps its id (Latin, in `dir="auto"` text).
 */
function Changes({ changes }: { changes: ProfileChanges }) {
  const { t } = useTranslation();
  const names = useProfileSkillNames();
  const ids = (list: readonly string[] | undefined) => names(list ?? []);
  const changed = changes.changed.map((c) => c.skill_id);
  const nothing =
    !changes.added.length && !changes.removed.length && !changed.length;
  return (
    <section className="card entry-section" aria-labelledby="section-changes">
      <h2 id="section-changes">{t("runs.changes.title")}</h2>
      {nothing && <p>{t("runs.changes.none")}</p>}
      {changes.added.length > 0 && (
        <p dir="auto">
          {t("runs.changes.added", { skills: ids(changes.added) })}
        </p>
      )}
      {changes.removed.length > 0 && (
        <p dir="auto">
          {t("runs.changes.removed", { skills: ids(changes.removed) })}
        </p>
      )}
      {changed.length > 0 && (
        <p dir="auto">
          {t("runs.changes.changed", { skills: ids(changed) })}
        </p>
      )}
      {!nothing && (
        <p>{t("runs.changes.unchanged", { count: changes.unchanged })}</p>
      )}
      {(changes.judged_by_rules?.length ?? 0) > 0 && (
        <p dir="auto">
          {t("runs.changes.judged_by_rules", {
            skills: ids(changes.judged_by_rules),
          })}
        </p>
      )}
      <p>
        <Link to="/skills">{t("runs.see_skills")}</Link>
      </p>
    </section>
  );
}

/**
 * `names(ids)`: the skills' names in the interface language, joined the way it lists
 * things. Until GET /skills answers, or if it fails, the ids are shown instead: the
 * changes are still readable, only less friendly.
 */
function useProfileSkillNames() {
  const language = useInterfaceLanguage();
  const { name } = useSkillNames();
  const [skills, setSkills] = useState<Map<string, Skill>>(new Map());
  useEffect(() => {
    listSkills()
      .then((list) => setSkills(new Map(list.map((s) => [s.skill_id, s]))))
      .catch(() => setSkills(new Map()));
  }, []);
  return (ids: readonly string[]) => {
    const shown = ids.map((id) => {
      const skill = skills.get(id);
      return skill ? name(skill) : id;
    });
    return new Intl.ListFormat(language, { type: "conjunction" }).format(shown);
  };
}
