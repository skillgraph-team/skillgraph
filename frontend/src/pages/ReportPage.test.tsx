/**
 * Tests for the report page (M8.4): starting "Find internships", following its progress
 * until the report appears, the report itself (skills, matches, gaps, next steps, links
 * only from the list), printing, a run that failed, and the page in Arabic (right to left).
 */
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { ReportView } from "../api/report";
import type { Run } from "../api/runs";
import type { Skill } from "../api/skills";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.report;

afterEach(() => {
  vi.unstubAllGlobals();
});

function names(en: string, ar = en) {
  return { en, fr: en, ar };
}

function skill(id: string, name: string, fields: Partial<Skill>): Skill {
  return {
    id: `us-${id}`,
    skill_id: id,
    names: names(name),
    category: "language",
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
    self_described: false,
    repos: "none",
    evidence: [],
    ...fields,
  };
}

const SKILLS: Skill[] = [
  skill("python", "Python", { status: "demonstrated" }),
  skill("sql", "SQL", { status: "demonstrated" }),
  skill("git", "Git", { status: "claimed" }),
  skill("php", "PHP", { status: "claimed", hidden: true }),
];

const RUN: Run = {
  id: "run-1",
  workflow: "find_internships",
  system: "multi_agent",
  status: "running",
  stop_reason: null,
  error: null,
  language: "fr",
  llm_calls: 0,
  tokens_in: 0,
  tokens_out: 0,
  started_at: "2026-11-30T10:00:00Z",
  finished_at: null,
  result: null,
  timeline: [],
};

const DONE: ReportView = {
  run: {
    id: "run-1",
    status: "succeeded",
    stop_reason: null,
    error: null,
    language: "fr",
    started_at: "2026-11-30T10:00:00Z",
    finished_at: "2026-11-30T10:04:00Z",
    agents_reached: ["opportunity", "evidence", "matching", "development"],
  },
  report: {
    language: "fr",
    postings_considered: 33,
    read_by_agent: 5,
    matches: [
      {
        opportunity: {
          id: "o-1",
          title: "Stage développeur backend",
          organization: "Acme",
          kind: "internship",
          location: "Alger",
          language: "fr",
          url: null,
          posted_on: null,
        },
        category: "partial",
        requirements_by: "multi_agent",
        explained_by: "agent",
        headline: "Votre CV montre Python, demandé par cette offre.",
        gaps: [
          {
            skill_id: "docker",
            names: names("Docker", "دوكر"),
            priority: 1,
            importance: "required",
            kind: "missing",
            raw_text: "Docker",
          },
          {
            skill_id: "git",
            names: names("Git"),
            priority: 2,
            importance: "required",
            kind: "weak",
            raw_text: "Git",
          },
        ],
        recommendations: [
          {
            skill_id: "docker",
            names: names("Docker", "دوكر"),
            priority: 1,
            importance: "required",
            kind: "missing",
            project_idea: "Conteneurisez votre API Python avec un Dockerfile.",
            how_to_show: "Publiez le Dockerfile dans le dépôt.",
            resources: [
              {
                id: "r10",
                title: "Docker: Get started",
                url: "https://docs.docker.com/get-started/",
                type: "docs",
                language: "en",
              },
            ],
            written_by: "agent",
            self_test_id: "quiz-docker",
          },
          {
            skill_id: "git",
            names: names("Git"),
            priority: 2,
            importance: "required",
            kind: "weak",
            project_idea: null,
            how_to_show: null,
            resources: [
              {
                id: "r337",
                title: "Pro Git (en français)",
                url: "https://git-scm.com/book/fr/v2",
                type: "docs",
                language: "fr",
              },
            ],
            written_by: "rules",
            self_test_id: null,
          },
        ],
        advised_by: "agent",
        self_described_only: false,
      },
    ],
  },
};

function openReport(report: ReportView | null, language: "en" | "ar" = "en", skills = SKILLS) {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.setSkills(EMAIL, skills);
  backend.setReport(EMAIL, report);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={["/report"]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

describe("a report whose GitHub data was removed (M18.4)", () => {
  it("says its matches are gone, not that nothing could be compared", async () => {
    openReport({ ...DONE, report: { ...DONE.report!, matches: [] } });
    expect(await screen.findByText(T.matches.removed)).toBeTruthy();
    expect(screen.queryByText(T.matches.empty)).toBeNull();
    expect(screen.getByRole("button", { name: T.start_again })).toBeTruthy();
  });

  it("keeps the old sentence when there was no posting to compare", async () => {
    openReport({ ...DONE, report: { ...DONE.report!, postings_considered: 0, matches: [] } });
    expect(await screen.findByText(T.matches.empty)).toBeTruthy();
  });

  it("removed during the run: no report, so it says why and offers a new one", async () => {
    openReport({ ...DONE, report: null });
    expect(await screen.findByText(en.runs.no_result)).toBeTruthy();
    expect(screen.getByRole("button", { name: T.start_again })).toBeTruthy();
  });
});

describe("the report page", () => {
  it("offers to find internships when it was never run, and starts it", async () => {
    const backend = openReport(null);
    expect(await screen.findByText(T.intro)).toBeTruthy();
    backend.queueRun(EMAIL, RUN);

    fireEvent.click(screen.getByRole("button", { name: T.start }));

    const progress = within(
      await screen.findByRole("region", { name: T.progress.title }),
    );
    expect(backend.calls).toContain("POST /runs");
    expect(backend.bodies[backend.calls.indexOf("POST /runs")]).toEqual({
      workflow: "find_internships",
    });
    expect(
      progress.getByText(T.progress.phase.rank, { exact: false }),
    ).toBeTruthy();
    const link = screen.getByRole("link", { name: T.see_run });
    expect(link.getAttribute("href")).toBe("/runs/run-1");
  });

  it("shows which part of the workflow is running, then the report", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const backend = openReport({
        run: { ...DONE.run, status: "running", finished_at: null,
               agents_reached: ["opportunity", "evidence"] }, // prettier-ignore
        report: null,
      });
      const progress = within(
        await screen.findByRole("region", { name: T.progress.title }),
      );
      const phases = progress.getAllByRole("listitem");
      expect(phases.map((li) => li.className)).toEqual([
        "phase-done",
        "phase-done",
        "phase-current",
        "phase-waiting",
      ]);

      backend.setReport(EMAIL, DONE);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2500);
      });
      expect(
        await screen.findByRole("region", { name: T.matches.title }),
      ).toBeTruthy();
    } finally {
      vi.useRealTimers();
    }
  });

  it("a failed check while running keeps the progress, goes on, and clears the error", async () => {
    // Audit fix: the error stayed on screen for good, and the follow-up stopped.
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const backend = openReport({
        run: { ...DONE.run, status: "running", finished_at: null,
               agents_reached: ["opportunity"] }, // prettier-ignore
        report: null,
      });
      await screen.findByRole("region", { name: T.progress.title });
      backend.answerNextWith(500, { detail: { code: "server_error" } });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2500);
      });
      expect(await screen.findByRole("alert")).toBeTruthy();
      expect(screen.getByRole("region", { name: T.progress.title })).toBeTruthy();

      backend.setReport(EMAIL, DONE);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2500);
      });
      expect(await screen.findByRole("region", { name: T.matches.title })).toBeTruthy();
      expect(screen.queryByRole("alert")).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows the skills, the matches, their gaps and next steps", async () => {
    openReport(DONE);
    const skills = within(
      await screen.findByRole("region", { name: T.skills.title }),
    );
    expect(
      await skills.findByText("Demonstrated (2):", { exact: false }),
    ).toBeTruthy();
    expect(skills.getByText("Python and SQL")).toBeTruthy();
    expect(skills.getByText("Git")).toBeTruthy();
    expect(skills.queryByText(/PHP/)).toBeNull(); // hidden
    expect(screen.queryByText(en.matches.self_described_only)).toBeNull();

    const matches = within(
      screen.getByRole("region", { name: T.matches.title }),
    );
    expect(matches.getByText("Postings compared: 33")).toBeTruthy();
    const match = within(
      matches.getByRole("article", { name: "Stage développeur backend" }),
    );
    expect(match.getByText(en.matches.category.partial)).toBeTruthy();
    const headline = match.getByText(DONE.report!.matches[0]!.headline!);
    expect(headline.getAttribute("lang")).toBe("fr");
    expect(
      match.getByText(`· ${T.gaps.kind.missing}`, { exact: false }),
    ).toBeTruthy();
    expect(
      match.getByText(`· ${T.gaps.kind.weak}`, { exact: false }),
    ).toBeTruthy();

    const idea = match.getByText(
      "Conteneurisez votre API Python avec un Dockerfile.",
    );
    expect(idea.getAttribute("lang")).toBe("fr");
    expect(idea.getAttribute("dir")).toBe("auto");
    expect(match.getByText(T.next_steps.rules)).toBeTruthy(); // Git: resources only
    const links = match.getAllByRole("link").map((a) => a.getAttribute("href"));
    expect(links).toEqual([
      "https://docs.docker.com/get-started/",
      "/skills/docker/self-test", // Docker has a self-test (M11.10); Git doesn't
      "https://git-scm.com/book/fr/v2",
      "/matches/o-1",
    ]);
    expect(match.getByRole("link", { name: T.next_steps.self_test })).toBeTruthy();
  });

  it("lists apart the skills only the student describes (D-050)", async () => {
    openReport(DONE, "en", [
      ...SKILLS,
      skill("rust", "Rust", { status: "demonstrated", self_described: true }),
    ]);
    const skills = within(await screen.findByRole("region", { name: T.skills.title }));
    expect(await skills.findByText("Demonstrated (2):", { exact: false })).toBeTruthy();
    const line = skills.getByText("Described by you (1):", { exact: false }).closest("p");
    expect(line?.textContent).toContain("Rust");
  });

  it("prints with the browser", async () => {
    const print = vi.fn();
    vi.stubGlobal("print", print);
    openReport(DONE);
    fireEvent.click(await screen.findByRole("button", { name: T.print }));
    expect(print).toHaveBeenCalledOnce();
  });

  it("labels a match that rests only on what the student describes (M18.5)", async () => {
    const report = DONE.report!;
    openReport({
      ...DONE,
      report: { ...report, matches: report.matches.map((m) => ({ ...m, self_described_only: true })) },
    });
    expect(await screen.findByText(en.matches.self_described_only)).toBeTruthy();
  });

  it("says why the last run ended, and offers to try again", async () => {
    openReport({
      run: { ...DONE.run, status: "stopped", stop_reason: "max_time",
             agents_reached: ["opportunity"] }, // prettier-ignore
      report: null,
    });
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(en.errors.max_time);
    expect(screen.getByRole("button", { name: T.start_again })).toBeTruthy();
  });

  it("refuses a second run while one is going on", async () => {
    const backend = openReport(null);
    await screen.findByText(T.intro);
    backend.answerNextWith(409, { detail: { code: "run_already_active" } });
    fireEvent.click(screen.getByRole("button", { name: T.start }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(en.errors.run_already_active);
  });

  it("is in Arabic, right to left, with skill names in Arabic", async () => {
    openReport(DONE, "ar");
    expect(
      await screen.findByRole("heading", { name: ar.report.title, level: 1 }),
    ).toBeTruthy();
    expect(document.documentElement.dir).toBe("rtl");
    const match = within(
      await screen.findByRole("article", { name: "Stage développeur backend" }),
    );
    expect(match.getAllByText("دوكر").length).toBe(2); // the gap and its next step
    expect(match.getByText(ar.report.next_steps.title)).toBeTruthy();
    expect(
      match.getByRole("link", { name: ar.report.next_steps.self_test }).getAttribute("href"),
    ).toBe("/skills/docker/self-test");
  });
});
