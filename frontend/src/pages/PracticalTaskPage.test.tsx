/**
 * Tests for the practical task screens (M11.7, on M11.6's API): the rules first, then the
 * task with its statement, the link to the starting files and the steps, then the check,
 * which follows GitHub by itself (waiting → checking → passed) until the result. A failed
 * check says why and which files. In English, and with the statement in French under the
 * Arabic interface (right to left around a left-to-right statement). Plus: no task for a
 * skill, GitHub consent missing, and the link from the quiz page.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { AssessmentSummary, CheckResult } from "../api/assessments";
import { polling } from "../components/taskPolling";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { type FakeTask, fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.practical_task;
const REPO = "me/my-solution";

beforeEach(() => {
  polling.ms = 20; // check again quickly in tests
});

afterEach(() => {
  vi.unstubAllGlobals();
  polling.ms = 15_000;
});

function summary(fields: Partial<AssessmentSummary> = {}): AssessmentSummary {
  return {
    id: "task-python",
    skill_id: "python",
    format: "practical_task",
    available: true,
    question_count: 5,
    time_limit_seconds: 7 * 86_400,
    pass_mark: 5,
    attempts_allowed: 2,
    attempts_used: 0,
    next_attempt_at: null,
    open_attempt_id: null,
    last_passed_at: null,
    ...fields,
  };
}

const TASK: FakeTask = {
  summary: summary(),
  en: { title: "Write a slugify function", statement: "Write `slugify(text)` in `solution.py`." },
  fr: { title: "Écrire une fonction slugify", statement: "Écrivez `slugify(text)` dans `solution.py`." },
  template_repo: "skillgraph-team/spike-task-slugify",
  student_files: ["solution.py"],
};

function check(state: CheckResult["state"], reason: string | null = null, files: string[] = []) {
  return {
    state,
    reason,
    files,
    commit: "a039721",
    run_url: state === "waiting" ? null : "https://github.com/me/my-solution/actions/runs/1",
  };
}

function open(language: "en" | "ar" = "en", task: FakeTask | null = TASK, path = "/skills/python/task") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  if (task) backend.setTask("python", task);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

async function startAndCheck(language: "en" | "ar", startName: string, checkName: string) {
  fireEvent.click(await screen.findByRole("button", { name: startName }));
  const repo = await screen.findByRole("textbox");
  fireEvent.change(repo, { target: { value: REPO } });
  fireEvent.click(screen.getByRole("button", { name: checkName }));
  return language;
}

describe("the practical task screens", () => {
  it("shows the rules, the task and its steps, then follows GitHub until the pass", async () => {
    const backend = open();
    backend.queueChecks(check("waiting", "no_run_yet"), check("checking", "in_progress"), check("passed"));

    expect(await screen.findByText(T.unsupervised)).toBeTruthy();
    expect(screen.getByText(T.rule_tests.replace("{{count}}", "5"))).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: T.start }));

    const statement = await screen.findByRole("heading", { name: "Write a slugify function" });
    expect(statement.getAttribute("lang")).toBe("en");
    expect(
      screen.getByRole("link", { name: T.open_template }).getAttribute("href"),
    ).toBe("https://github.com/skillgraph-team/spike-task-slugify");
    expect(screen.getByText(T.step_code.replace("{{files}}", "solution.py"))).toBeTruthy();

    fireEvent.change(screen.getByRole("textbox"), { target: { value: REPO } });
    fireEvent.click(screen.getByRole("button", { name: T.check }));

    expect(await screen.findByText(T.status.waiting)).toBeTruthy();
    expect(screen.getByText(T.auto)).toBeTruthy();
    expect(await screen.findByText(T.status.checking)).toBeTruthy(); // checked again by itself
    expect(await screen.findByText(en.self_test.passed)).toBeTruthy();
    expect(screen.getByText(en.self_test.passed_note)).toBeTruthy();
    expect(backend.calls.filter((c) => c.endsWith("/check"))).toHaveLength(3);
    expect(backend.bodies.at(-1)).toEqual({ repo: REPO });
  });

  it("says why a check failed and which files, and lets the student check again", async () => {
    const backend = open();
    backend.queueChecks(check("failed", "files_changed", ["tests/test_solution.py"]), check("failed", "tests_failed"));
    await startAndCheck("en", T.start, T.check);

    expect(await screen.findByText(T.reason.files_changed)).toBeTruthy();
    expect(screen.getByText("tests/test_solution.py")).toBeTruthy();
    expect(screen.getByRole("link", { name: T.see_run })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: T.check_again }));
    expect(await screen.findByText(T.reason.tests_failed)).toBeTruthy();
    expect(screen.queryByText(en.self_test.result_title)).toBeNull(); // still open
  });

  it("shows the statement in French under the Arabic interface, right to left around it", async () => {
    const backend = open("ar");
    backend.queueChecks(check("passed"));
    const A = ar.practical_task;

    expect(await screen.findByText(A.unsupervised)).toBeTruthy();
    expect(document.documentElement.dir).toBe("rtl");
    const start = screen.getByRole("button", { name: A.start });
    expect(start).toHaveProperty("disabled", true); // no default language with Arabic
    fireEvent.click(screen.getByRole("radio", { name: ar.self_test.lang_fr }));
    fireEvent.click(start);

    const title = await screen.findByRole("heading", { name: "Écrire une fonction slugify" });
    expect(title.getAttribute("lang")).toBe("fr");
    expect(title.getAttribute("dir")).toBe("ltr");
    fireEvent.change(screen.getByRole("textbox"), { target: { value: REPO } });
    fireEvent.click(screen.getByRole("button", { name: A.check }));
    expect(await screen.findByText(ar.self_test.passed)).toBeTruthy();
  });

  it("says so when the skill has no practical task", async () => {
    open("en", null);
    expect(await screen.findByText(T.none)).toBeTruthy();
  });

  it("explains a missing GitHub account or consent", async () => {
    const backend = open();
    backend.queueChecks({ error: "github_consent_required", status: 409 });
    await startAndCheck("en", T.start, T.check);

    expect(await screen.findByText(en.errors.github_consent_required)).toBeTruthy();
  });

  it("is linked from the quiz page when the skill has one", async () => {
    open("en", TASK, "/skills/python/self-test");

    fireEvent.click(await screen.findByRole("link", { name: T.take }));

    expect(await screen.findByText(T.unsupervised)).toBeTruthy();
  });
});
