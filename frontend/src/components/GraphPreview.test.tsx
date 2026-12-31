/** The dashboard's small graph (M20.3): the strongest skills only, and nothing without skills. */
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Skill } from "../api/skills";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
afterEach(() => vi.unstubAllGlobals());

const skill = (n: number, fields: Partial<Skill> = {}): Skill => ({
  id: `u${n}`, skill_id: `s${n}`, names: { en: `Skill ${n}`, fr: `Skill ${n}`, ar: `Skill ${n}` },
  category: "tool", status: "demonstrated", confidence: "high",
  reason: { code: "concrete_work", evidence_id: null }, hidden: false, disputed: false, note: null,
  produced_by: "rules", agent_run_id: null, agent_language: null, code_check: null,
  self_described: false, repos: "none", evidence: [], ...fields,
});

function open(skills: Skill[]) {
  const backend = fakeBackend();
  backend.addUser("me@example.com", "a long enough password", "en");
  backend.setSkills("me@example.com", skills);
  backend.logIn("me@example.com");
  render(<MemoryRouter initialEntries={["/"]}><App /></MemoryRouter>);
}

it("draws the strongest shown skills and links to the full graph", async () => {
  open([skill(0, { hidden: true }), ...Array.from({ length: 10 }, (_, n) => skill(n + 1))]);
  const link = await screen.findByRole("link", { name: en.dashboard.graph.open });
  expect(link.getAttribute("href")).toBe("/skills/graph");
  const drawn = [...document.querySelectorAll(".graph-preview .graph-node-skill")];
  expect(drawn.map((n) => n.textContent)).toEqual(
    Array.from({ length: 8 }, (_, n) => `Skill ${n + 1}`));
});

it("isn't shown without skills", async () => {
  open([]);
  expect(await screen.findByText(en.dashboard.skills.empty, { exact: false })).toBeTruthy();
  expect(screen.queryByText(en.dashboard.graph.title)).toBeNull();
});
