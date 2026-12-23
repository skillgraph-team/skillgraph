/**
 * Tests for the self-test screens (M11.5, D-040): the rules first (with the "not
 * supervised, practice only" warning), then the questions with a timer, then the result
 * with explanations. A full quiz in English, and in French with the interface in Arabic
 * (right to left, questions left to right). Only native radios and buttons, so it works
 * with the keyboard alone. Plus: no quiz for a skill, a blocked retry, a late submission,
 * and the link from a skill.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { AssessmentSummary } from "../api/assessments";
import type { Skill } from "../api/skills";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { type FakeQuiz, type FakeQuizQuestion, fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.self_test;
const LEVELS = ["easy", "easy", "medium", "medium", "hard", "hard"] as const;

afterEach(() => {
  vi.unstubAllGlobals();
});

const QUESTIONS: FakeQuizQuestion[] = LEVELS.map((difficulty, i) => ({
  id: `q${i + 1}`,
  difficulty,
  answer: i % 3,
  en: {
    prompt: `What does \`f(${i})\` return? (en)`,
    options: [`one ${i}`, `two ${i}`, `three ${i}`],
    explanation: `EN explanation ${i}`,
  },
  fr: {
    prompt: `Que renvoie \`f(${i})\` ? (fr)`,
    options: [`un ${i}`, `deux ${i}`, `trois ${i}`],
    explanation: `FR explication ${i}`,
  },
}));

function summary(fields: Partial<AssessmentSummary> = {}): AssessmentSummary {
  return {
    id: "quiz-python",
    skill_id: "python",
    format: "quiz",
    available: true,
    question_count: 6,
    time_limit_seconds: 540,
    pass_mark: 5,
    attempts_allowed: 3,
    attempts_used: 0,
    next_attempt_at: null,
    open_attempt_id: null,
    last_passed_at: null,
    ...fields,
  };
}

const QUIZ: FakeQuiz = { summary: summary(), questions: QUESTIONS };

function open(language: "en" | "ar" = "en", quiz: FakeQuiz | null = QUIZ) {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  if (quiz) backend.setQuiz("python", quiz);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={["/skills/python/self-test"]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

/** Picks the right option for the first `right` questions and a wrong one for the rest. */
function answer(right: number, language: "en" | "fr") {
  QUESTIONS.forEach((q, i) => {
    const option = i < right ? q.answer : (q.answer + 1) % 3;
    const group = screen.getByRole("group", { name: new RegExp(`${i + 1}\\D+6`) });
    fireEvent.click(within(group).getByRole("radio", { name: q[language].options[option] }));
  });
}

describe("the self-test screens", () => {
  it("shows the rules first, then a full quiz in English, graded with explanations", async () => {
    open();

    expect(await screen.findByText(T.unsupervised)).toBeTruthy();
    expect(screen.getByText(T.rule_pass.replace("{{pass}}", "5"))).toBeTruthy();
    expect(screen.getByRole("radio", { name: T.lang_en })).toHaveProperty("checked", true);
    fireEvent.click(screen.getByRole("button", { name: T.start }));

    expect((await screen.findByRole("timer")).textContent).toMatch(/\d+:\d\d/);
    expect(screen.getAllByRole("group")).toHaveLength(6);
    expect(screen.getAllByRole("radio")).toHaveLength(18);
    const content = document.querySelector("[data-quiz-content]");
    expect(content?.getAttribute("lang")).toBe("en");
    expect(screen.queryByText(/EN explanation/)).toBeNull();
    answer(5, "en");
    fireEvent.click(screen.getByRole("button", { name: T.submit }));

    expect(await screen.findByRole("heading", { name: T.result_title })).toBeTruthy();
    expect(screen.getByText(T.passed)).toBeTruthy();
    expect(screen.getByText("5 of 6 correct")).toBeTruthy();
    expect(screen.getByText(T.passed_note)).toBeTruthy();
    expect(screen.getAllByText(/EN explanation/)).toHaveLength(6);
    expect(screen.getAllByText(T.incorrect)).toHaveLength(1);
  });

  it("runs in French with the interface in Arabic, right to left around left-to-right questions", async () => {
    open("ar");
    const A = ar.self_test;

    expect(await screen.findByText(A.unsupervised)).toBeTruthy();
    expect(document.documentElement.dir).toBe("rtl");
    const start = screen.getByRole("button", { name: A.start });
    expect(start).toHaveProperty("disabled", true); // no default language with Arabic
    fireEvent.click(screen.getByRole("radio", { name: A.lang_fr }));
    expect(start).toHaveProperty("disabled", false);
    fireEvent.click(start);

    expect(await screen.findAllByText(/Que renvoie/, { selector: ".quiz-text" })).toHaveLength(6);
    const content = document.querySelector("[data-quiz-content]");
    expect(content?.getAttribute("lang")).toBe("fr");
    expect(content?.getAttribute("dir")).toBe("ltr");
    answer(2, "fr");
    fireEvent.click(screen.getByRole("button", { name: A.submit }));

    expect(await screen.findByText(A.not_passed)).toBeTruthy();
    expect(screen.getByText(A.not_passed_note)).toBeTruthy();
    expect(screen.getAllByText(/FR explication/)).toHaveLength(6);
  });

  it("says so when the skill has no self-test", async () => {
    open("en", null);

    expect(await screen.findByText(T.none)).toBeTruthy();
    expect(screen.queryByRole("button", { name: T.start })).toBeNull();
  });

  it("waits when the next attempt isn't allowed yet", async () => {
    const later = new Date(Date.now() + 3_600_000).toISOString();
    open("en", { summary: summary({ next_attempt_at: later, attempts_used: 1 }), questions: QUESTIONS });

    expect(await screen.findByText(/^Next attempt possible on /)).toBeTruthy();
    expect(screen.getByRole("button", { name: T.start })).toHaveProperty("disabled", true);
  });

  it("a submission that arrives too late shows time's up and counts as not passed", async () => {
    const backend = open();
    fireEvent.click(await screen.findByRole("button", { name: T.start }));
    await screen.findByRole("timer");
    answer(6, "en");
    backend.expireNextSubmit();
    fireEvent.click(screen.getByRole("button", { name: T.submit }));

    expect(await screen.findByText(T.times_up)).toBeTruthy();
    expect(await screen.findByText(T.not_passed)).toBeTruthy();
    expect(screen.getByText(T.incomplete_note)).toBeTruthy();
  });

  it("a submission that failed for a moment can be sent again", async () => {
    // Audit fix: the form remembered it had been sent and ignored every later click.
    const backend = open();
    fireEvent.click(await screen.findByRole("button", { name: T.start }));
    await screen.findByRole("timer");
    answer(5, "en");
    backend.answerNextWith(500, { detail: { code: "server_error" } });
    fireEvent.click(screen.getByRole("button", { name: T.submit }));
    expect(await screen.findByRole("alert")).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: T.submit }));
    expect(await screen.findByText(T.passed)).toBeTruthy();
  });

  it("is reached from a skill on the skills screen", async () => {
    const backend = fakeBackend();
    backend.addUser(EMAIL, "a long enough password", "en");
    const python: Skill = {
      id: "us-python",
      skill_id: "python",
      names: { en: "Python", fr: "Python", ar: "Python" },
      category: "language",
      status: "claimed",
      confidence: "medium",
      reason: { code: "named_in_list", evidence_id: "e1" },
      hidden: false,
      disputed: false,
      note: null,
      produced_by: "rules",
      agent_run_id: null,
      agent_language: null,
      code_check: null,
      supported_by_cv_only: false,
      repos: "none",
      evidence: [],
    };
    backend.setSkills(EMAIL, [python]);
    backend.setQuiz("python", QUIZ);
    backend.logIn(EMAIL);
    render(
      <MemoryRouter initialEntries={["/skills"]}>
        <App />
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByRole("button", { name: /^Python/ }));
    fireEvent.click(screen.getByRole("link", { name: T.take }));

    expect(
      await screen.findByRole("heading", { name: T.title.replace("{{skill}}", "Python") }),
    ).toBeTruthy();
  });
});
