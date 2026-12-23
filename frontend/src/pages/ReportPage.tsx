/**
 * The report (/report, logged-in users only, M8.4): one printable page with the
 * student's skills, best matches, gaps and next steps, from the latest "Find internships"
 * run (GET /report).
 *
 * - Never run: what the report is, and a "Find internships" button (POST /runs).
 * - Running: which part of the workflow it's in (`PHASES`, from the agents reached so
 *   far), asked again every `REFRESH_MS`, and a link to the run's timeline.
 * - Failed or stopped: why, a link to the timeline, and the button to try again.
 * - Succeeded without a report (GitHub data was removed while it ran): says so, and the
 *   button to run it again.
 * - Succeeded: the report (components/ReportBody.tsx), a Print button (the browser's
 *   print, which leaves out the header and the buttons, index.css), the date, a link to
 *   the timeline, and the button to run it again.
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { ApiError } from "../api/client";
import { codeKey, type ErrorKey, errorKey } from "../api/errors";
import { getReport, type ReportRun, type ReportView } from "../api/report";
import { startRun } from "../api/runs";
import { ReportBody } from "../components/ReportBody";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

const REFRESH_MS = 2000;

/** The parts of the workflow, in order, and the agents that show each has started. */
const PHASES = [
  { key: "rank", agents: [] },
  { key: "read", agents: ["opportunity"] },
  { key: "match", agents: ["evidence", "matching"] },
  { key: "advise", agents: ["development"] },
] as const;

type PhaseState = "done" | "current" | "waiting";

function phaseStates(run: ReportRun): PhaseState[] {
  let current = 0;
  PHASES.forEach((phase, i) => {
    if (phase.agents.some((a) => run.agents_reached.includes(a))) current = i;
  });
  return PHASES.map((_, i) =>
    i < current ? "done" : i === current ? "current" : "waiting",
  );
}

function Progress({ run }: { run: ReportRun }) {
  const { t } = useTranslation();
  const states = phaseStates(run);
  return (
    <section className="card entry-section" aria-labelledby="report-progress">
      <h2 id="report-progress">{t("report.progress.title")}</h2>
      <ol className="report-phases">
        {PHASES.map((phase, i) => (
          <li key={phase.key} className={`phase-${states[i]}`}>
            {t(`report.progress.phase.${phase.key}`)}
            {" · "}
            <span className="dates">
              {t(`report.progress.state.${states[i] ?? "waiting"}`)}
            </span>
          </li>
        ))}
      </ol>
      <p className="dates">{t("report.progress.wait")}</p>
    </section>
  );
}

export function ReportPage() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const [view, setView] = useState<ReportView | null>(null);
  const [never, setNever] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [starting, setStarting] = useState(false);
  const [failedChecks, setFailedChecks] = useState(0);

  const load = useCallback(() => {
    getReport()
      .then((answer) => {
        setView(answer);
        setNever(false);
        setFailure(null); // an earlier failed check is over
      })
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.code === "not_found") {
          setView(null);
          setNever(true);
        } else {
          setFailure(errorKey(error));
          setFailedChecks((n) => n + 1); // keeps the follow-up below going
        }
      });
  }, []);

  useEffect(load, [load]);

  // Follow a running run until it has ended; a failed check keeps the report shown and
  // tries again.
  const running = view?.run.status === "running";
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(load, REFRESH_MS);
    return () => clearTimeout(timer);
  }, [running, view, failedChecks, load]);

  const start = () => {
    setStarting(true);
    setFailure(null);
    startRun("find_internships")
      .then(load)
      .catch((error: unknown) => setFailure(errorKey(error)))
      .finally(() => setStarting(false));
  };

  const run = view?.run ?? null;
  const report = view?.report ?? null;
  const timeline = run && (
    <Link to={`/runs/${encodeURIComponent(run.id)}`}>
      {t("report.see_run")}
    </Link>
  );
  const startButton = (
    <button
      className="primary"
      type="button"
      onClick={start}
      disabled={starting || running}
      aria-busy={starting}
    >
      {never ? t("report.start") : t("report.start_again")}
    </button>
  );

  return (
    <main className="report-page">
      <h1>{t("report.title")}</h1>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!view && !never && !failure && (
        <p className="loading" role="status">{t("report.loading")}</p>
      )}

      {never && (
        <>
          <p>{t("report.intro")}</p>
          <div className="buttons">{startButton}</div>
        </>
      )}

      {run && running && (
        <>
          <Progress run={run} />
          <p className="no-print">{timeline}</p>
        </>
      )}

      {run && (run.status === "failed" || run.status === "stopped") && (
        <>
          <p className="alert alert-error" role="alert">
            {t("report.ended", { status: t(`runs.status.${run.status}`) })}{" "}
            {t(codeKey(run.stop_reason ?? run.error?.code ?? "unknown"))}
          </p>
          <p className="no-print">{timeline}</p>
          <div className="buttons">{startButton}</div>
        </>
      )}

      {run && run.status === "succeeded" && !report && (
        <>
          <p className="alert alert-info">{t("runs.no_result")}</p>
          <p className="no-print">{timeline}</p>
          <div className="buttons">{startButton}</div>
        </>
      )}

      {run && run.status === "succeeded" && report && (
        <>
          <p className="dates">
            {t("report.made_on", {
              date: formatDate(
                new Date(run.finished_at ?? run.started_at),
                language,
                {
                  dateStyle: "long",
                },
              ),
            })}
          </p>
          <div className="buttons no-print">
            <button type="button" onClick={() => window.print()}>
              {t("report.print")}
            </button>
            {startButton}
          </div>
          <p className="no-print">{timeline}</p>
          <ReportBody report={report} />
        </>
      )}
    </main>
  );
}
