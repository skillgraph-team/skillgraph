/**
 * Tests for the run timeline screen (M5.6): a test run's summary and every step of its
 * timeline, a partial run, an unknown run, and the screen in Arabic (right to left).
 */
import { act, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Run, TimelineEntry } from "../api/runs";
import type { Skill } from "../api/skills";
import { i18n } from "../i18n";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.runs;

afterEach(() => {
  vi.unstubAllGlobals();
});

function entry(
  sequence: number,
  fields: Partial<TimelineEntry>,
): TimelineEntry {
  return {
    sequence,
    task_id: "t-1",
    sender: "orchestrator",
    recipient: "matching",
    task: "match_profile",
    status: "pending",
    attempt: 1,
    tokens_in: 0,
    tokens_out: 0,
    duration_ms: null,
    error_code: null,
    at: "2026-11-28T10:00:00Z",
    ...fields,
  };
}

/** A run whose first step needed a retry, and whose second step hit the call limit. */
const STOPPED: Run = {
  id: "run-1",
  workflow: "find_internships",
  system: "multi_agent",
  status: "stopped",
  stop_reason: "max_llm_calls",
  error: { code: "max_llm_calls", step: "advice", steps: [] },
  language: "en",
  llm_calls: 30,
  tokens_in: 12000,
  tokens_out: 3400,
  started_at: "2026-11-28T10:00:00Z",
  finished_at: "2026-11-28T10:02:00Z",
  result: null,
  timeline: [
    entry(1, {}),
    entry(2, { status: "running" }),
    entry(3, {
      status: "retrying",
      duration_ms: 1500,
      error_code: "llm_unavailable",
    }),
    entry(4, { status: "running", attempt: 2 }),
    entry(5, {
      status: "succeeded",
      attempt: 2,
      duration_ms: 2250,
      tokens_in: 1200,
      tokens_out: 300,
    }),
    entry(6, {
      task_id: "t-2",
      recipient: "development",
      task: "suggest_next_steps",
    }),
    entry(7, {
      task_id: "t-2",
      recipient: "development",
      task: "suggest_next_steps",
      status: "failed",
      duration_ms: 0,
      error_code: "max_llm_calls",
    }),
  ],
};

async function openRun(
  run: Run | null,
  id = "run-1",
  language: "en" | "ar" = "en",
) {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  if (run) backend.addRun(EMAIL, run);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={[`/runs/${id}`]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

/** A profile skill with only the fields the run screen reads. */
function skill(id: string, names: Skill["names"]): Skill {
  return {
    id: `us-${id}`,
    skill_id: id,
    names,
    category: null,
    status: "claimed",
    confidence: "medium",
    reason: { code: "named_in_list", evidence_id: null },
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
}

describe("the run screen", () => {
  it("shows the summary: status, why it ended, counters", async () => {
    await openRun(STOPPED);
    const summary = within(
      await screen.findByRole("region", { name: T.summary.title }),
    );
    expect(summary.getByText(T.status.stopped)).toBeTruthy();
    expect(summary.getByText(en.errors.max_llm_calls)).toBeTruthy();
    expect(
      summary.getByText(T.failed_step.replace("{{step}}", "advice")),
    ).toBeTruthy();
    expect(summary.getByText(T.workflow.find_internships)).toBeTruthy();
    expect(summary.getByText(T.system.multi_agent)).toBeTruthy();
    expect(summary.getByText("30")).toBeTruthy();
    expect(summary.getByText("12,000 / 3,400")).toBeTruthy();
  });

  it("shows every step of the timeline in order: agent, status, time, tokens, errors", async () => {
    await openRun(STOPPED);
    const timeline = within(
      await screen.findByRole("table", { name: T.timeline.title }),
    );

    const rows = timeline.getAllByRole("row").slice(1); // the first row is the header
    expect(rows).toHaveLength(7);
    const cells = (row: number) =>
      within(rows[row] as HTMLElement)
        .getAllByRole("cell")
        .map((cell) => cell.textContent);

    expect(cells(0)).toEqual([
      "1",
      T.agent.matching,
      "match_profile",
      T.message_status.pending,
      "1",
      "",
      "",
      "",
    ]);
    expect(cells(2)).toEqual([
      "3",
      T.agent.matching,
      "match_profile",
      T.message_status.retrying,
      "1",
      "1.5s",
      "0 / 0",
      en.errors.llm_unavailable,
    ]);
    expect(cells(4)).toEqual([
      "5",
      T.agent.matching,
      "match_profile",
      T.message_status.succeeded,
      "2",
      "2.3s",
      "1,200 / 300",
      "",
    ]);
    expect(cells(6)?.[1]).toBe(T.agent.development);
    expect(cells(6)?.[7]).toBe(en.errors.max_llm_calls);
  });

  it("says why a run that succeeded has no result, and keeps its timeline (M18.4)", async () => {
    await openRun({ ...STOPPED, status: "succeeded", stop_reason: null, error: null, result: null });
    expect(await screen.findByText(T.no_result)).toBeTruthy();
    expect(screen.getByRole("table", { name: T.timeline.title })).toBeTruthy();
  });

  it("lists the optional steps that couldn't be done", async () => {
    await openRun({
      ...STOPPED,
      status: "succeeded",
      stop_reason: null,
      error: {
        code: "optional_steps_failed",
        step: null,
        steps: ["questionable", "advice"],
      },
    });
    const summary = within(
      await screen.findByRole("region", { name: T.summary.title }),
    );
    expect(summary.getByText(T.status.succeeded)).toBeTruthy();
    expect(summary.getByText(en.errors.optional_steps_failed)).toBeTruthy();
    expect(
      summary.getByText(
        T.optional_failed.replace("{{steps}}", "questionable and advice"),
      ),
    ).toBeTruthy();
  });

  it("says when a run is still going and has no steps yet", async () => {
    await openRun({
      ...STOPPED,
      status: "running",
      stop_reason: null,
      error: null,
      finished_at: null,
      timeline: [],
    });
    const summary = within(
      await screen.findByRole("region", { name: T.summary.title }),
    );
    expect(summary.getByText(T.status.running)).toBeTruthy();
    expect(summary.getByText(T.summary.not_finished)).toBeTruthy();
    expect(screen.getByText(T.timeline.empty)).toBeTruthy();
  });

  it("says so when the run doesn't exist or isn't the user's", async () => {
    await openRun(null, "someone-elses");
    expect((await screen.findByRole("alert")).textContent).toBe(
      en.errors.not_found,
    );
  });

  it("is in Arabic, right to left, with codes kept left to right", async () => {
    await i18n.changeLanguage("ar");
    await openRun(STOPPED, "run-1", "ar");
    await screen.findByRole("heading", { name: ar.runs.title });

    expect(document.documentElement.dir).toBe("rtl");
    expect(
      screen.getByRole("columnheader", { name: ar.runs.timeline.agent }),
    ).toBeTruthy();
    expect(screen.getAllByText(ar.runs.message_status.retrying)).toHaveLength(
      1,
    );
    expect(screen.getAllByText("match_profile")[0]?.getAttribute("dir")).toBe(
      "ltr",
    );
  });
});

describe("a build_profile run (M6.5)", () => {
  const BUILT: Run = {
    ...STOPPED,
    workflow: "build_profile",
    status: "succeeded",
    stop_reason: null,
    error: null,
    result: {
      added: ["ci-cd"],
      removed: ["excel"],
      changed: [
        {
          skill_id: "python",
          before: { status: "claimed", confidence: "medium" },
          after: { status: "demonstrated", confidence: "high" },
        },
      ],
      unchanged: 4,
    },
  };

  it("shows what changed since the last build, and a link to the skills", async () => {
    await openRun(BUILT);
    const changes = within(
      await screen.findByRole("region", { name: T.changes.title }),
    );
    expect(
      changes.getByText(T.changes.added.replace("{{skills}}", "ci-cd")),
    ).toBeTruthy();
    expect(
      changes.getByText(T.changes.removed.replace("{{skills}}", "excel")),
    ).toBeTruthy();
    expect(
      changes.getByText(T.changes.changed.replace("{{skills}}", "python")),
    ).toBeTruthy();
    expect(
      changes.getByText(T.changes.unchanged.replace("{{count}}", "4")),
    ).toBeTruthy();
    expect(
      screen.getByRole("link", { name: T.see_skills }).getAttribute("href"),
    ).toBe("/skills");
  });

  it("says that no agent was needed when the rules decided everything (M18.8)", async () => {
    await openRun({ ...BUILT, timeline: [] });
    expect(await screen.findByText(T.timeline.not_needed)).toBeTruthy();
    expect(screen.queryByText(T.timeline.empty)).toBeNull();
  });

  it("lists the skills the rules judged when the AI's check failed", async () => {
    await openRun({
      ...BUILT,
      result: { ...BUILT.result!, judged_by_rules: ["docker", "python"] },
    });
    const changes = within(
      await screen.findByRole("region", { name: T.changes.title }),
    );
    expect(
      changes.getByText(
        T.changes.judged_by_rules.replace("{{skills}}", "docker and python"),
      ),
    ).toBeTruthy();
  });

  it("names the skills in the interface language, joined the Arabic way (M9.6)", async () => {
    const backend = fakeBackend();
    backend.addUser(EMAIL, "a long enough password", "ar");
    backend.addRun(EMAIL, {
      ...BUILT,
      result: { added: ["python", "sql"], removed: ["excel"], changed: [], unchanged: 0 },
    });
    // excel is gone from the profile, so only its id is known.
    backend.setSkills(EMAIL, [
      skill("python", { en: "Python", fr: "Python", ar: "Python" }),
      skill("sql", { en: "Databases", fr: "Bases de données", ar: "قواعد البيانات" }),
    ]);
    backend.logIn(EMAIL);
    await i18n.changeLanguage("ar");
    render(
      <MemoryRouter initialEntries={["/runs/run-1"]}>
        <App />
      </MemoryRouter>,
    );
    const A = ar.runs.changes;
    const changes = within(await screen.findByRole("region", { name: A.title }));
    expect(
      await changes.findByText(A.added.replace("{{skills}}", "Python وقواعد البيانات")),
    ).toBeTruthy();
    expect(changes.getByText(A.removed.replace("{{skills}}", "excel"))).toBeTruthy();
    await i18n.changeLanguage("en");
  });

  it("says when nothing changed", async () => {
    await openRun({
      ...BUILT,
      result: { added: [], removed: [], changed: [], unchanged: 6 },
    });
    expect(await screen.findByText(T.changes.none)).toBeTruthy();
  });

  it("follows a running run until it ends", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const backend = await openRun({
        ...BUILT,
        status: "running",
        result: null,
        finished_at: null,
      });
      const summary = within(
        await screen.findByRole("region", { name: T.summary.title }),
      );
      expect(summary.getByText(T.status.running)).toBeTruthy();

      backend.updateRun(EMAIL, "run-1", {
        status: "succeeded",
        finished_at: "2026-11-29T10:05:00Z",
      });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2500);
      });
      expect(await summary.findByText(T.status.succeeded)).toBeTruthy();
    } finally {
      vi.useRealTimers();
    }
  });

  it("keeps the run on screen when one check fails, and goes on checking", async () => {
    // Audit fix: a moment without the backend replaced the run with an error, for good.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const backend = await openRun({
        ...BUILT,
        status: "running",
        result: null,
        finished_at: null,
      });
      const summary = within(
        await screen.findByRole("region", { name: T.summary.title }),
      );
      backend.answerNextWith(500, { detail: { code: "server_error" } });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2500);
      });
      expect(await screen.findByRole("alert")).toBeTruthy();
      expect(summary.getByText(T.status.running)).toBeTruthy();

      backend.updateRun(EMAIL, "run-1", {
        status: "succeeded",
        finished_at: "2026-11-29T10:05:00Z",
      });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2500);
      });
      expect(await summary.findByText(T.status.succeeded)).toBeTruthy();
    } finally {
      vi.useRealTimers();
    }
  });
});
