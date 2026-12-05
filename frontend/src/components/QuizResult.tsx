/**
 * A finished self-test attempt (M11.5): passed or not passed, the score, what that means
 * for the profile (D-040: a pass is a claim, "Self-tested"; anything else changes nothing),
 * then each question with the student's answer, whether it was right and the explanation.
 * Which option was right is never shown: the server doesn't send it (T-327).
 */
import { useTranslation } from "react-i18next";

import type { Attempt } from "../api/assessments";
import { QuizText } from "./QuizText";

interface Props {
  attempt: Attempt;
  /** The answers arrived after the deadline (the server answered `assessment_expired`). */
  timesUp: boolean;
  formatDate(iso: string): string;
}

export function QuizResult({ attempt, timesUp, formatDate }: Props) {
  const { t } = useTranslation();
  const result = attempt.result;
  if (!result) return null;
  const note = result.incomplete
    ? "self_test.incomplete_note"
    : result.passed
      ? "self_test.passed_note"
      : "self_test.not_passed_note";
  const content = { lang: attempt.content_language, dir: "ltr" as const };

  return (
    <section className="stack" aria-labelledby="quiz-result">
      <h2 id="quiz-result">{t("self_test.result_title")}</h2>
      {timesUp && (
        <p className="alert alert-error" role="alert">
          {t("self_test.times_up")}
        </p>
      )}
      <p className={`alert ${result.passed ? "alert-success" : "alert-info"}`}>
        <strong>{t(result.passed ? "self_test.passed" : "self_test.not_passed")}</strong>
        {" · "}
        <span>{t("self_test.score", { score: result.score, total: result.max_score })}</span>
      </p>
      <p>{t(note)}</p>
      {!result.passed && result.next_attempt_at && (
        <p className="hint">{t("self_test.next_at", { date: formatDate(result.next_attempt_at) })}</p>
      )}
      <ol className="stack quiz-review">
        {attempt.questions.map((question) => {
          const chosen =
            question.chosen_option === null
              ? null
              : (question.options[question.chosen_option] ?? null);
          return (
            <li key={question.id} className="card stack">
              <div {...content}>
                <QuizText text={question.prompt} />
              </div>
              <p>
                <span>{t("self_test.your_answer")}</span>{" "}
                {chosen === null ? (
                  <span>{t("self_test.no_answer")}</span>
                ) : (
                  <span {...content}>
                    <QuizText text={chosen} inline />
                  </span>
                )}
              </p>
              <p className={question.correct ? "quiz-correct" : "quiz-incorrect"}>
                <strong>{t(question.correct ? "self_test.correct" : "self_test.incorrect")}</strong>
              </p>
              {question.explanation && (
                <div>
                  <p className="hint">{t("self_test.explanation")}</p>
                  <div {...content}>
                    <QuizText text={question.explanation} />
                  </div>
                </div>
              )}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
