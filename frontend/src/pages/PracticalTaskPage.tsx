/**
 * Practical task screen (/skills/:skillId/task, logged-in users only, M11.7): a skill's
 * practical task, done alone as practice (D-040), checked by GitHub (D-021).
 *
 * 1. The rules first: how many tests, 7 days, attempts used, that it isn't supervised,
 *    that a GitHub account with consent is needed. The student picks English or French
 *    for the statement (the default is the interface language when it's one of them).
 * 2. The task: its statement (in its own language, left to right), the deadline, the steps
 *    (copy the starting files with GitHub's "Use this template", write the code, push),
 *    and the check (components/TaskCheck.tsx), which follows GitHub until the result.
 * 3. The result: passed (the skill shows as self-tested) or not passed.
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useParams } from "react-router";

import {
  type AssessmentSummary,
  type Attempt,
  type ContentLanguage,
  checkAttempt,
  getAttempt,
  listAssessments,
  startAttempt,
} from "../api/assessments";
import { type ErrorKey, errorKey } from "../api/errors";
import { QuizText } from "../components/QuizText";
import { TaskCheck } from "../components/TaskCheck";
import { safeHttpUrl } from "../links/safeUrl";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

const CONTENT_LANGUAGES: ContentLanguage[] = ["en", "fr"];

export function PracticalTaskPage() {
  const { skillId = "" } = useParams();
  const location = useLocation();
  const skillName = (location.state as { name?: string } | null)?.name ?? skillId;
  const { t, i18n } = useTranslation();
  /** undefined while loading; null when the skill has no practical task. */
  const [summary, setSummary] = useState<AssessmentSummary | null | undefined>(undefined);
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [chosen, setChosen] = useState<ContentLanguage | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [busy, setBusy] = useState(false);
  const language =
    chosen ?? CONTENT_LANGUAGES.find((code) => code === i18n.resolvedLanguage) ?? null;

  useEffect(() => {
    listAssessments(skillId)
      .then((list) => setSummary(list.find((a) => a.format === "practical_task") ?? null))
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [skillId]);

  // Through i18n/format.ts: Western digits in Arabic too (D-012).
  const interfaceLanguage = useInterfaceLanguage();
  const dateOf = (iso: string) =>
    formatDate(new Date(iso), interfaceLanguage, { dateStyle: "medium", timeStyle: "short" });

  async function run(call: () => Promise<Attempt>) {
    setBusy(true);
    setFailure(null);
    try {
      setAttempt(await call());
    } catch (error) {
      setFailure(errorKey(error));
    } finally {
      setBusy(false);
    }
  }

  const check = useCallback(
    (repo: string) => {
      if (!attempt) return;
      const id = attempt.id;
      setBusy(true);
      setFailure(null);
      checkAttempt(id, repo)
        .then(setAttempt)
        .catch((error: unknown) => setFailure(errorKey(error)))
        .finally(() => setBusy(false));
    },
    [attempt],
  );

  const back = <Link to="/skills">{t("practical_task.back")}</Link>;
  const task = attempt?.task;
  const result = attempt?.result;

  return (
    <main className="self-test-page stack">
      <h1>{t("practical_task.title", { skill: skillName })}</h1>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {summary === undefined && !failure && (
        <p className="loading" role="status">
          {t("practical_task.loading")}
        </p>
      )}
      {summary === null && (
        <>
          <p className="empty-state">{t("practical_task.none")}</p>
          <p>{back}</p>
        </>
      )}

      {summary && !attempt && (
        <section className="card stack" aria-labelledby="task-rules">
          <h2 id="task-rules">{t("self_test.rules_title")}</h2>
          <ul>
            <li>{t("practical_task.rule_tests", { count: summary.question_count })}</li>
            <li>
              {t("practical_task.rule_time", {
                days: Math.round(summary.time_limit_seconds / 86_400),
              })}
            </li>
            <li>
              {t("practical_task.rule_attempts", {
                used: summary.attempts_used,
                allowed: summary.attempts_allowed,
              })}
            </li>
          </ul>
          <p className="alert alert-info">{t("practical_task.unsupervised")}</p>
          <p className="hint">{t("practical_task.github_needed")}</p>
          {summary.open_attempt_id ? (
            <div className="buttons">
              <button
                className="primary"
                type="button"
                disabled={busy}
                onClick={() => void run(() => getAttempt(summary.open_attempt_id ?? ""))}
              >
                {t("practical_task.continue")}
              </button>
            </div>
          ) : (
            <>
              <fieldset className="field">
                <legend>{t("self_test.language_label")}</legend>
                <p className="hint">{t("self_test.language_hint")}</p>
                {CONTENT_LANGUAGES.map((code) => (
                  <label key={code} className="quiz-option">
                    <input
                      type="radio"
                      name="content-language"
                      checked={language === code}
                      onChange={() => setChosen(code)}
                    />
                    {t(`self_test.lang_${code}`)}
                  </label>
                ))}
              </fieldset>
              {summary.next_attempt_at && (
                <p className="hint">
                  {t("self_test.next_at", { date: dateOf(summary.next_attempt_at) })}
                </p>
              )}
              <div className="buttons">
                <button
                  className="primary"
                  type="button"
                  disabled={busy || !language || !summary.available || summary.next_attempt_at !== null}
                  onClick={() => language && void run(() => startAttempt(summary.id, language))}
                >
                  {t("practical_task.start")}
                </button>
              </div>
            </>
          )}
          <p>{back}</p>
        </section>
      )}

      {task && attempt && (
        <section className="card stack" aria-labelledby="task-statement">
          <h2 id="task-statement" lang={attempt.content_language} dir="ltr">
            {task.title}
          </h2>
          <p lang={attempt.content_language} dir="ltr">
            <QuizText text={task.statement} inline />
          </p>
          <p className="hint">
            {t("practical_task.estimate", { hours: task.hours })}
            {attempt.state === "in_progress" &&
              ` · ${t("practical_task.due", { date: dateOf(attempt.deadline_at) })}`}
          </p>
          {attempt.state === "in_progress" && (
            <>
              <h3>{t("practical_task.steps_title")}</h3>
              <ol>
                <li>
                  {t("practical_task.step_template")}{" "}
                  <a href={safeHttpUrl(task.template_url)} target="_blank" rel="noreferrer">
                    {t("practical_task.open_template")}
                  </a>
                </li>
                <li>
                  {t("practical_task.step_code", { files: task.student_files.join(", ") })}
                </li>
                <li>{t("practical_task.step_push")}</li>
                <li>{t("practical_task.step_check")}</li>
              </ol>
            </>
          )}
        </section>
      )}

      {attempt?.state === "in_progress" && (
        <TaskCheck attempt={attempt} busy={busy} onCheck={check} formatDate={dateOf} />
      )}

      {result && (
        <section className="stack" aria-labelledby="task-result">
          <h2 id="task-result">{t("self_test.result_title")}</h2>
          <p className={`alert ${result.passed ? "alert-success" : "alert-info"}`}>
            <strong>{t(result.passed ? "self_test.passed" : "self_test.not_passed")}</strong>
          </p>
          <p>
            {t(
              result.incomplete
                ? "self_test.incomplete_note"
                : result.passed
                  ? "self_test.passed_note"
                  : "self_test.not_passed_note",
            )}
          </p>
          {!result.passed && result.next_attempt_at && (
            <p className="hint">
              {t("self_test.next_at", { date: dateOf(result.next_attempt_at) })}
            </p>
          )}
          <p>{back}</p>
        </section>
      )}
    </main>
  );
}
