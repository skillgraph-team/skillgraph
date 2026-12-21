/**
 * The questions of a self-test attempt (M11.5): one fieldset of radio buttons per question,
 * a timer and a progress line, and "Submit my answers". Native radios and buttons only,
 * so it works with the keyboard alone (Tab between questions, arrows between options).
 *
 * The timer is a display: the deadline that counts is the server's (`deadline_at`). The
 * difference between the server's clock and this computer's (`server_now`) is taken once,
 * so a wrong computer clock doesn't change it. At zero, the answers are sent by themselves;
 * the server then decides whether they arrived in time.
 *
 * The labels around the questions follow the interface language; the questions themselves
 * are in the attempt's content language (en or fr), marked with `lang` and left to right.
 */
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import type { Attempt } from "../api/assessments";
import { QuizText } from "./QuizText";

interface Props {
  attempt: Attempt;
  busy: boolean;
  onSubmit(answers: Record<string, number>): void;
}

function clock(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  return `${minutes}:${String(seconds % 60).padStart(2, "0")}`;
}

function useSecondsLeft(attempt: Attempt): number {
  const [offset] = useState(() => Date.parse(attempt.server_now) - Date.now());
  const [now, setNow] = useState(() => Date.now() + offset);
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now() + offset), 1000);
    return () => clearInterval(timer);
  }, [offset]);
  return Math.max(0, Math.round((Date.parse(attempt.deadline_at) - now) / 1000));
}

export function QuizForm({ attempt, busy, onSubmit }: Props) {
  const { t } = useTranslation();
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const secondsLeft = useSecondsLeft(attempt);
  const sent = useRef(false);
  const latest = useRef(answers);
  const total = attempt.questions.length;

  useEffect(() => {
    latest.current = answers;
  }, [answers]);

  // A send that ended without leaving the quiz (a network error) may be tried again.
  const wasBusy = useRef(busy);
  useEffect(() => {
    if (wasBusy.current && !busy) sent.current = false;
    wasBusy.current = busy;
  }, [busy]);

  useEffect(() => {
    if (secondsLeft === 0 && !sent.current) {
      sent.current = true;
      onSubmit(latest.current);
    }
  }, [secondsLeft, onSubmit]);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (sent.current) return;
    sent.current = true;
    onSubmit(answers);
  }

  return (
    <form className="stack quiz" onSubmit={submit}>
      <div className="quiz-status">
        <p role="timer" className="quiz-timer">
          {t("self_test.time_left", { time: clock(secondsLeft) })}
        </p>
        <p className="hint">
          {t("self_test.progress", { done: Object.keys(answers).length, total })}
        </p>
      </div>
      {attempt.questions.map((question) => (
        <fieldset key={question.id} className="card quiz-question">
          <legend>{t("self_test.question_n", { n: question.position, total })}</legend>
          <div data-quiz-content lang={attempt.content_language} dir="ltr" className="stack">
            <div>
              <QuizText text={question.prompt} />
            </div>
            {question.options.map((option, index) => (
              <label key={index} className="quiz-option">
                <input
                  type="radio"
                  name={question.id}
                  checked={answers[question.id] === index}
                  onChange={() => setAnswers((current) => ({ ...current, [question.id]: index }))}
                />
                <QuizText text={option} inline />
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <div className="buttons">
        <button className="primary" type="submit" disabled={busy}>
          {t("self_test.submit")}
        </button>
        {busy && (
          <span className="loading" role="status">
            {t("self_test.submitting")}
          </span>
        )}
      </div>
    </form>
  );
}
