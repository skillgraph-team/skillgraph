/**
 * Tests for the dashboard (M3.8, M8.4): its four sections, recent activity from the
 * sources, and the skills, best matches and next steps from the latest report.
 */
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { MatchDetail } from "../api/matches";
import type { ReportView } from "../api/report";
import type { Skill } from "../api/skills";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";

afterEach(() => {
  vi.unstubAllGlobals();
});

function SKILL(id: string, name: string, fields: Partial<Skill> = {}): Skill {
  return {
    id: `us-${id}`,
    skill_id: id,
    names: { en: name, fr: name, ar: name },
    category: "language",
    status: "demonstrated",
    confidence: "high",
    reason: { code: "concrete_work", evidence_id: null },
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

const POSTING = {
  id: "o-1",
  title: "Backend intern",
  organization: "Acme",
  kind: "internship",
  location: null,
  language: "en",
  url: null,
  posted_on: null,
};

const MATCH: MatchDetail = {
  posting_closed: false,
  opportunity: POSTING,
  category: "partial",
  score: 0.5,
  produced_by: "rules",
  explained_by: "rules",
  headline: null,
  required_matched: 1,
  required_total: 2,
  top_matched: [],
  top_gaps: [],
  self_described_only: false,
  agent_run_id: null,
  language: "en",
  updated_at: "2026-11-30T10:00:00Z",
  level_fits: null,
  explanation: null,
  next_step: null,
  rules_explanation: [],
  skills: [],
  gaps: [],
  recommendations: [],
};

const DOCKER = {
  skill_id: "docker",
  names: { en: "Docker", fr: "Docker", ar: "Docker" },
};

const REPORT: ReportView = {
  run: {
    id: "run-1",
    status: "succeeded",
    stop_reason: null,
    error: null,
    language: "en",
    started_at: "2026-11-30T10:00:00Z",
    finished_at: "2026-11-30T10:04:00Z",
    agents_reached: ["opportunity", "matching", "development"],
  },
  report: {
    language: "en",
    postings_considered: 3,
    read_by_agent: 1,
    matches: [
      {
        opportunity: POSTING,
        category: "partial",
        requirements_by: "multi_agent",
        explained_by: "agent",
        headline: null,
        gaps: [
          {
            ...DOCKER,
            priority: 1,
            importance: "required",
            kind: "missing",
            raw_text: "Docker",
          },
        ],
        recommendations: [
          {
            ...DOCKER,
            priority: 1,
            importance: "required",
            kind: "missing",
            project_idea: "Containerise your API.",
            how_to_show: "Publish the Dockerfile.",
            resources: [],
            written_by: "agent",
            self_test_id: null,
          },
        ],
        advised_by: "agent",
        self_described_only: false,
      },
    ],
  },
};

function openDashboard(sources = 0, language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  for (let i = 1; i <= sources; i++) {
    backend.addSource(EMAIL, {
      id: `s-${i}`,
      kind: "github_repo",
      title: `me/repo-${i}`,
      language: "en",
      url: `https://github.com/me/repo-${i}`,
      created_at: "2026-11-26T10:00:00Z",
    });
  }
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={["/"]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

describe("the dashboard", () => {
  it("is titled Dashboard (literal: the key was once overwritten by another page)", async () => {
    openDashboard();
    expect(await screen.findByRole("heading", { level: 1, name: "Dashboard" })).toBeTruthy();
  });

  it("has the four sections", async () => {
    openDashboard();
    await screen.findByRole("heading", { name: en.dashboard.title });
    for (const name of [
      "skills",
      "opportunities",
      "gaps",
      "activity",
    ] as const) {
      expect(
        screen.getByRole("region", { name: en.dashboard[name].title }),
      ).toBeTruthy();
    }
  });

  it("invites to start when there are no skills, matches or report yet", async () => {
    openDashboard();
    const skills = within(
      await screen.findByRole("region", { name: en.dashboard.skills.title }),
    );
    expect(
      await skills.findByText(en.dashboard.skills.empty, { exact: false }),
    ).toBeTruthy();
    const matches = within(
      screen.getByRole("region", { name: en.dashboard.opportunities.title }),
    );
    expect(
      await matches.findByRole("link", { name: en.dashboard.opportunities.go }),
    ).toBeTruthy();
    const gaps = within(
      screen.getByRole("region", { name: en.dashboard.gaps.title }),
    );
    expect(await gaps.findByText(en.dashboard.gaps.never)).toBeTruthy();
    expect(
      gaps
        .getByRole("link", { name: en.dashboard.gaps.open })
        .getAttribute("href"),
    ).toBe("/report");
  });

  it("shows the skills, the best matches and the report's next steps", async () => {
    const backend = openDashboard();
    backend.setSkills(EMAIL, [
      SKILL("python", "Python"),
      SKILL("git", "Git", { hidden: true }),
      SKILL("rust", "Rust", { self_described: true }),
    ]);
    backend.setMatches(EMAIL, [MATCH]);
    backend.setReport(EMAIL, REPORT);
    cleanup();
    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );
    const skills = within(
      await screen.findByRole("region", { name: en.dashboard.skills.title }),
    );
    expect(await skills.findByText("Skills: 2")).toBeTruthy(); // the hidden one isn't counted
    expect(skills.getByText("Python and Rust")).toBeTruthy();
    // Only the student describes Rust (D-050).
    expect(skills.getByText(/^1 backed by your own work/)).toBeTruthy();
    const matches = within(
      screen.getByRole("region", { name: en.dashboard.opportunities.title }),
    );
    expect(await matches.findByText("Backend intern")).toBeTruthy();
    expect(matches.getByText(en.matches.category.partial)).toBeTruthy();
    const gaps = within(
      screen.getByRole("region", { name: en.dashboard.gaps.title }),
    );
    expect(await gaps.findByText("Docker")).toBeTruthy();
    expect(gaps.getByText("Containerise your API.").getAttribute("lang")).toBe(
      "en",
    );
  });

  it("asks to add a source when there is none yet", async () => {
    openDashboard();
    const activity = within(
      await screen.findByRole("region", { name: en.dashboard.activity.title }),
    );
    const link = await activity.findByRole("link", {
      name: en.dashboard.activity.start,
    });
    expect(link.getAttribute("href")).toBe("/sources");
  });

  it("shows the five latest sources", async () => {
    openDashboard(7);
    const activity = within(
      await screen.findByRole("region", { name: en.dashboard.activity.title }),
    );
    await activity.findByText("me/repo-7");
    expect(activity.getAllByRole("listitem")).toHaveLength(5);
    expect(
      activity.getByRole("link", { name: en.dashboard.activity.all }),
    ).toBeTruthy();
  });

  it("is in Arabic, right to left, when the account is", async () => {
    openDashboard(0, "ar");
    expect(
      await screen.findByRole("heading", { name: ar.dashboard.title }),
    ).toBeTruthy();
    expect(document.documentElement.dir).toBe("rtl");
  });
});
