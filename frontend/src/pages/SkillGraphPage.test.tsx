/**
 * The skill graph screen (M16.4) with the pretend backend: the drawing's nodes are
 * buttons that open their details, the list view says the same in text, hidden skills
 * are left out, and Arabic gets translated labels and right-to-left nodes.
 * jsdom has no ResizeObserver, which React Flow needs, so a do-nothing one is stubbed.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Skill, SkillRelations } from "../api/skills";
import type { SourceSummary } from "../api/sources";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.skill_graph;

// Set once for the file (not stubbed per test): React Flow still uses it while unmounting.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};

afterEach(() => {
  vi.unstubAllGlobals();
});

function skill(id: string, name: string, fields: Partial<Skill> = {}): Skill {
  return {
    id: `us-${id}`,
    skill_id: id,
    names: { en: name, fr: name, ar: name },
    category: "tool",
    status: "demonstrated",
    confidence: "high",
    reason: { code: "concrete_work", evidence_id: `e-${id}` },
    hidden: false,
    disputed: false,
    note: null,
    produced_by: "rules",
    agent_run_id: null,
    agent_language: null,
    code_check: null,
    self_described: false,
    repos: "none",
    evidence: [
      {
        id: `e-${id}`,
        source_id: "repo-1",
        type: "repo_dependency",
        quote: `${name} in requirements.txt`,
        location: {},
        language: "en",
        judgement: "supports",
        reason_code: "concrete_work",
        explanation: null,
      },
    ],
    ...fields,
  };
}

const SKILLS = [
  skill("postgresql", "PostgreSQL"),
  skill("python", "Python", { status: "claimed", confidence: "low" }),
  skill("secret", "Hidden skill", { hidden: true }),
];
const RELATIONS: SkillRelations = {
  groups: [
    { skill_id: "sql", names: { en: "SQL", fr: "SQL", ar: "SQL" } },
    {
      skill_id: "databases",
      names: { en: "Databases", fr: "Bases de données", ar: "قواعد البيانات" },
    },
  ],
  relations: [
    { child_id: "postgresql", parent_id: "sql" },
    { child_id: "sql", parent_id: "databases" },
  ],
};
const REPO: SourceSummary = {
  id: "repo-1",
  kind: "github_repo",
  title: "library-api",
  language: "en",
  url: "https://github.com/example/library-api",
  created_at: "2026-12-01T10:00:00Z",
};

function open(skills: Skill[] = SKILLS, language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.setSkills(EMAIL, skills);
  backend.setRelations(EMAIL, RELATIONS);
  backend.addSource(EMAIL, REPO);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={["/skills/graph"]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

/** A node of the drawing (the panel can have a button with the same name). */
async function node(name: RegExp, label = T.graph_label) {
  const canvas = await screen.findByRole("group", { name: label });
  return within(canvas).findByRole("button", { name, hidden: true });
}

describe("SkillGraphPage", () => {
  it("draws skills, groups and sources, without hidden skills", async () => {
    open();
    expect(await screen.findByRole("heading", { name: T.title })).toBeTruthy();
    for (const name of [/^PostgreSQL/, /^Python/, /^SQL/, /^Databases/, /^library-api/]) {
      expect(await node(name)).toBeTruthy();
    }
    expect(screen.queryByRole("button", { name: /Hidden skill/, hidden: true })).toBeNull();
    expect(within(screen.getByRole("complementary")).getByText(T.select_hint)).toBeTruthy();
  });

  it("shows a skill's groups and evidence when it is selected", async () => {
    open();
    fireEvent.click(await node(/^PostgreSQL/));
    const panel = screen.getByRole("complementary");
    expect(within(panel).getByText("Part of: SQL and Databases")).toBeTruthy();
    expect(within(panel).getByText("PostgreSQL")).toBeTruthy();
    expect((await node(/^PostgreSQL/)).getAttribute("aria-pressed")).toBe("true");
  });

  it("lists the skills under a group and those a source supports", async () => {
    open();
    fireEvent.click(await node(/^Databases/));
    let panel = screen.getByRole("complementary");
    expect(within(panel).getByRole("heading", { name: T.skills_under })).toBeTruthy();
    expect(within(panel).getAllByRole("listitem").map((li) => li.textContent)).toEqual([
      "PostgreSQL demonstrated",
    ]);

    fireEvent.click(await node(/^library-api/));
    panel = screen.getByRole("complementary");
    expect(within(panel).getAllByRole("listitem")).toHaveLength(2);
  });

  it("puts the student in the centre, with the same details and highlights (M20.2)", async () => {
    open();
    fireEvent.click(await screen.findByRole("button", { name: T.view_centred }));
    expect(await node(new RegExp(`^${T.you}`))).toBeTruthy();
    expect((await node(/^PostgreSQL/)).textContent).toContain(en.skills.status.demonstrated);

    fireEvent.click(await node(/^PostgreSQL/));
    const panel = screen.getByRole("complementary");
    expect(within(panel).getByText("Part of: SQL and Databases")).toBeTruthy();
    expect((await node(/^library-api/)).className).not.toContain("graph-node-dim");
    expect((await node(/^Python/)).className).toContain("graph-node-dim");
  });

  it("says the same in the list view", async () => {
    open();
    fireEvent.click(await screen.findByRole("button", { name: T.view_list }));
    const items = screen.getAllByRole("listitem");
    expect(items).toHaveLength(2);
    const [postgresql, python] = items as [HTMLElement, HTMLElement];
    expect(within(postgresql).getByText("Part of: SQL and Databases")).toBeTruthy();
    expect(within(postgresql).getByText("Evidence from: library-api")).toBeTruthy();
    expect(within(python).getByText(T.no_group)).toBeTruthy();
  });

  it("never says demonstrated for a skill only the student describes (D-050)", async () => {
    open([skill("postgresql", "PostgreSQL", { self_described: true })]);
    const label = en.skills.status.self_described;
    const drawn = await node(/^PostgreSQL/);
    expect(drawn.textContent).toContain(label);
    expect(drawn.className).toContain("graph-node-self_described");
    expect(drawn.className).not.toContain("graph-node-demonstrated");

    fireEvent.click(await node(/^Databases/));
    const panel = within(screen.getByRole("complementary"));
    expect(panel.getByText(label).className).toBe("badge badge-self_described");

    fireEvent.click(screen.getByRole("button", { name: T.view_list }));
    expect(screen.getByText(label).className).toBe("badge badge-self_described");
    expect(screen.queryByText(en.skills.status.demonstrated)).toBeNull();
  });

  it("says when there's nothing to draw", async () => {
    open([]);
    expect(await screen.findByText(T.empty)).toBeTruthy();
  });

  it("is translated and right to left in Arabic", async () => {
    open(SKILLS, "ar");
    expect(
      await screen.findByRole("heading", { name: ar.skill_graph.title }),
    ).toBeTruthy();
    expect((await node(/^قواعد البيانات/, ar.skill_graph.graph_label)).getAttribute("dir")).toBe("rtl");
    expect(
      screen.getByRole("button", { name: ar.skill_graph.controls.zoom_in, hidden: true }),
    ).toBeTruthy();
  });

  it("is linked from the skills page", async () => {
    const backend = fakeBackend();
    backend.addUser(EMAIL, "a long enough password", "en");
    backend.setSkills(EMAIL, SKILLS);
    backend.logIn(EMAIL);
    render(
      <MemoryRouter initialEntries={["/skills"]}>
        <App />
      </MemoryRouter>,
    );
    expect((await screen.findByRole("link", { name: T.open })).getAttribute("href")).toBe("/skills/graph");
  });
});
