/**
 * Run screen (/runs/:runId, logged-in users only): one agent run step by step. The
 * summary says how it ended and why, with its counters; the timeline lists every step
 * (components/RunTimeline.tsx). Another user's run, or an unknown id, shows "not found".
 * While a run is `running`, the page asks again every `REFRESH_MS`, so the timeline fills
 * in as steps end (M6.5). A "build_profile" run that ended shows what changed since the
 * last build, and a link to the skills; a "match_opportunity" run that succeeded links to
 * the match (M7.7). There is no list of runs yet.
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
import { RunTimeline } from "../components/RunTimeline";
import { formatDate, formatNumber } from "../i18n/format";
import { DEFAULT_LANGUAGE, LANGUAGE_CODES } from "../i18n/languages";

const REFRESH_MS = 2000;
const WORKFLOWS = [
  "build_profile",
  "find_internships",
  "find_internships_single",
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
    getRun(runId)
      .then((answer) => setLoaded({ id: runId, run: answer }))
      .catch((error: unknown) =>
        setLoaded({ id: runId, failure: errorKey(error) }),
      );
  }, [runId]);

  // Follow a running run: ask again a moment after each answer, until it has ended.
  useEffect(() => {
    if (run?.status !== "running") return;
    const timer = setTimeout(() => {
      getRun(runId)
        .then((answer) => setLoaded({ id: runId, run: answer }))
        .catch((error: unknown) =>
          setLoaded({ id: runId, failure: errorKey(error) }),
        );
    }, REFRESH_MS);
    return () => clearTimeout(timer);
  }, [run, runId]);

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
                          steps: run.error.steps.join(", "),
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
            <RunTimeline entries={run.timeline} language={language} />
          </section>
        </>
      )}
    </main>
  );
}

/** What a "build_profile" run changed (skill ids, kept as codes), and a link to the skills. */
function Changes({ changes }: { changes: ProfileChanges }) {
  const { t } = useTranslation();
  const changed = changes.changed.map((c) => c.skill_id);
  const nothing =
    !changes.added.length && !changes.removed.length && !changed.length;
  return (
    <section className="card entry-section" aria-labelledby="section-changes">
      <h2 id="section-changes">{t("runs.changes.title")}</h2>
      {nothing && <p>{t("runs.changes.none")}</p>}
      {changes.added.length > 0 && (
        <p dir="auto">
          {t("runs.changes.added", { skills: changes.added.join(", ") })}
        </p>
      )}
      {changes.removed.length > 0 && (
        <p dir="auto">
          {t("runs.changes.removed", { skills: changes.removed.join(", ") })}
        </p>
      )}
      {changed.length > 0 && (
        <p dir="auto">
          {t("runs.changes.changed", { skills: changed.join(", ") })}
        </p>
      )}
      {!nothing && (
        <p>{t("runs.changes.unchanged", { count: changes.unchanged })}</p>
      )}
      {(changes.judged_by_rules?.length ?? 0) > 0 && (
        <p dir="auto">
          {t("runs.changes.judged_by_rules", {
            skills: changes.judged_by_rules?.join(", "),
          })}
        </p>
      )}
      <p>
        <Link to="/skills">{t("runs.see_skills")}</Link>
      </p>
    </section>
  );
}
