/**
 * Self-test screen (/skills/:skillId/self-test, logged-in users only, M11.5): a skill's
 * quiz, taken alone as practice (D-040).
 *
 * 1. The rules first: number of questions, time, what passing means, attempts used, and
 *    that it isn't supervised (a pass shows as "Self-tested", never "Assessed"). The
 *    student picks English or French for the questions; the default is the interface
 *    language when it's one of them, and with the interface in Arabic there is none.
 * 2. The questions, with a timer (components/QuizForm.tsx).
 * 3. The result, with each question's explanation (components/QuizResult.tsx).
 *
 * An attempt already open (e.g. after a reload) is continued with its own questions and
 * time. When the answers arrive too late, the server stores the attempt as incomplete and
 * answers `assessment_expired`; the page then shows that result.
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useLocation, useParams } from "react-router";

import {
  type AssessmentSummary,
  type Attempt,
  type ContentLanguage,
  getAttempt,
  listAssessments,
  startAttempt,
  submitAttempt,
} from "../api/assessments";
import { ApiError } from "../api/client";
import { type ErrorKey, errorKey } from "../api/errors";
import { QuizForm } from "../components/QuizForm";
import { QuizResult } from "../components/QuizResult";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

const CONTENT_LANGUAGES: ContentLanguage[] = ["en", "fr"];

function defaultLanguage(interfaceLanguage: string | undefined): ContentLanguage | null {
  return CONTENT_LANGUAGES.find((code) => code === interfaceLanguage) ?? null;
}

export function SelfTestPage() {
  const { skillId = "" } = useParams();
  const location = useLocation();
  const skillName = (location.state as { name?: string } | null)?.name ?? skillId;
  const { t, i18n } = useTranslation();
  /** undefined while loading; null when the skill has no quiz. */
  const [quiz, setQuiz] = useState<AssessmentSummary | null | undefined>(undefined);
  const [hasTask, setHasTask] = useState(false);
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [chosen, setChosen] = useState<ContentLanguage | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [busy, setBusy] = useState(false);
  const [timesUp, setTimesUp] = useState(false);
  const language = chosen ?? defaultLanguage(i18n.resolvedLanguage);

  useEffect(() => {
    listAssessments(skillId)
      .then((list) => {
        setQuiz(list.find((a) => a.format === "quiz") ?? null);
        setHasTask(list.some((a) => a.format === "practical_task"));
      })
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

  const submit = useCallback(
    (answers: Record<string, number>) => {
      if (!attempt) return;
      const id = attempt.id;
      setBusy(true);
      setFailure(null);
      submitAttempt(id, answers)
        .then(setAttempt)
        .catch(async (error: unknown) => {
          if (error instanceof ApiError && error.code === "assessment_expired") {
            setTimesUp(true);
            setAttempt(await getAttempt(id));
          } else {
            setFailure(errorKey(error));
            setBusy(false); // with the message: the button works as soon as it shows
          }
        })
        .catch((error: unknown) => setFailure(errorKey(error)))
        .finally(() => setBusy(false));
    },
    [attempt],
  );

  const back = <Link to="/skills">{t("self_test.back")}</Link>;
  const taskLink = hasTask && !attempt && (
    <p>
      <Link to={`/skills/${encodeURIComponent(skillId)}/task`} state={{ name: skillName }}>
        {t("practical_task.take")}
      </Link>
    </p>
  );

  return (
    <main className="self-test-page stack">
      <h1>{t("self_test.title", { skill: skillName })}</h1>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {quiz === undefined && !failure && (
        <p className="loading" role="status">
          {t("self_test.loading")}
        </p>
      )}
      {taskLink}
      {quiz === null && (
        <>
          <p className="empty-state">{t("self_test.none")}</p>
          <p>{back}</p>
        </>
      )}
      {attempt?.state === "finished" && (
        <>
          <QuizResult attempt={attempt} timesUp={timesUp} formatDate={dateOf} />
          <p>{back}</p>
        </>
      )}
      {attempt?.state === "in_progress" && (
        <QuizForm attempt={attempt} busy={busy} onSubmit={submit} />
      )}
      {quiz && !attempt && (
        <section className="card stack" aria-labelledby="self-test-rules">
          <h2 id="self-test-rules">{t("self_test.rules_title")}</h2>
          <ul>
            <li>{t("self_test.rule_questions", { count: quiz.question_count })}</li>
            <li>
              {t("self_test.rule_time", { minutes: Math.round(quiz.time_limit_seconds / 60) })}
            </li>
            <li>{t("self_test.rule_pass", { pass: quiz.pass_mark })}</li>
            <li>
              {t("self_test.rule_attempts", {
                used: quiz.attempts_used,
                allowed: quiz.attempts_allowed,
              })}
            </li>
          </ul>
          <p className="alert alert-info">{t("self_test.unsupervised")}</p>
          {quiz.last_passed_at && (
            <p className="hint">
              {t("self_test.passed_before", { date: dateOf(quiz.last_passed_at) })}
            </p>
          )}
          {!quiz.available && <p className="empty-state">{t("self_test.unavailable")}</p>}
          {quiz.available && quiz.open_attempt_id && (
            <div className="buttons">
              <button
                className="primary"
                type="button"
                disabled={busy}
                onClick={() => void run(() => getAttempt(quiz.open_attempt_id ?? ""))}
              >
                {t("self_test.continue")}
              </button>
            </div>
          )}
          {quiz.available && !quiz.open_attempt_id && (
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
              {quiz.next_attempt_at && (
                <p className="hint">
                  {t("self_test.next_at", { date: dateOf(quiz.next_attempt_at) })}
                </p>
              )}
              <div className="buttons">
                <button
                  className="primary"
                  type="button"
                  disabled={busy || !language || quiz.next_attempt_at !== null}
                  onClick={() => language && void run(() => startAttempt(quiz.id, language))}
                >
                  {t("self_test.start")}
                </button>
              </div>
            </>
          )}
          <p>{back}</p>
        </section>
      )}
    </main>
  );
}
