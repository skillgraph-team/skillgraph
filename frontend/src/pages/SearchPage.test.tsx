/**
 * The search screen (M13.7) with the pretend backend: results with the caller's match
 * category, filters written to the page address (a shared address gives the same search),
 * the skill filter built from the user's skills, pagination, and Arabic.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { SearchItem } from "../api/opportunities";
import type { Skill } from "../api/skills";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const S = en.search;

afterEach(() => {
  vi.unstubAllGlobals();
});

function posting(n: number, fields: Partial<SearchItem> = {}, skills: string[] = []) {
  return {
    id: `p${n}`,
    title: `Posting ${n}`,
    organization: "Acme",
    kind: "internship" as const,
    location: "Algiers",
    language: "en",
    url: null,
    posted_on: "2026-12-01",
    work_mode: "on_site" as const,
    category: null,
    ...fields,
    skills,
  };
}

const POSTINGS = [
  posting(1, { title: "Python intern", category: "strong" }, ["python"]),
  posting(2, { title: "Java developer", kind: "job", work_mode: "remote", url: "https://example.com/2" }),
  posting(3, { title: "Stage data", language: "fr", location: "Oran" }, ["python"]),
];

const PYTHON: Skill = {
  id: "us-python",
  skill_id: "python",
  names: { en: "Python", fr: "Python", ar: "بايثون" },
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
  supported_by_cv_only: false,
  repos: "none",
  evidence: [],
};

function Address() {
  return <output data-testid="address">{useLocation().search}</output>;
}

function open(path = "/opportunities/search", postings = POSTINGS, language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.setSkills(EMAIL, [PYTHON]);
  backend.setSearchPostings(postings);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
      <Address />
    </MemoryRouter>,
  );
  return backend;
}

const titles = () =>
  within(screen.getByRole("list")).getAllByRole("listitem").map((li) => li.querySelector("bdi")?.textContent);

describe("SearchPage", () => {
  it("lists every posting with the caller's match category", async () => {
    open();
    expect(await screen.findByText("3 postings found")).toBeTruthy();
    expect(titles()).toEqual(["Python intern", "Java developer", "Stage data"]);
    expect(screen.getByRole("link", { name: "Python intern" }).getAttribute("href")).toBe("/matches/p1");
    expect(screen.getAllByText(S.not_matched)).toHaveLength(2);
    expect(screen.getByRole("link", { name: en.matches.see_posting }).getAttribute("href")).toBe(
      "https://example.com/2",
    );
  });

  it("writes the filters to the address and searches with them", async () => {
    const backend = open();
    await screen.findByText("3 postings found");
    fireEvent.change(screen.getByLabelText(S.q), { target: { value: "intern" } });
    fireEvent.change(screen.getByLabelText(S.kind), { target: { value: "internship" } });
    fireEvent.click(screen.getByRole("button", { name: S.submit }));
    expect(await screen.findByText("1 postings found")).toBeTruthy();
    expect(screen.getByTestId("address").textContent).toBe("?q=intern&kind=internship");
    expect(backend.calls.at(-1)).toBe(
      "GET /opportunities/search?q=intern&kind=internship&page=1&page_size=20",
    );
  });

  it("gives the same search from a shared address, with the form filled in", async () => {
    open("/opportunities/search?skill=python&language=fr");
    expect(await screen.findByText("1 postings found")).toBeTruthy();
    expect(titles()).toEqual(["Stage data"]);
    expect((screen.getByLabelText(S.skill) as HTMLSelectElement).value).toBe("python");
    expect((screen.getByLabelText(S.language) as HTMLSelectElement).value).toBe("fr");
  });

  it("offers the user's skills as the skill filter, and clears the filters", async () => {
    open("/opportunities/search?work_mode=remote");
    expect(await screen.findByText("1 postings found")).toBeTruthy();
    const skill = screen.getByLabelText(S.skill);
    expect(await within(skill).findByRole("option", { name: "Python" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: S.clear }));
    expect(await screen.findByText("3 postings found")).toBeTruthy();
    expect(screen.getByTestId("address").textContent).toBe("");
  });

  it("pages through many results", async () => {
    const many = Array.from({ length: 25 }, (_, n) => posting(n + 1));
    open("/opportunities/search?q=posting", many);
    expect(await screen.findByText("Page 1 of 2")).toBeTruthy();
    expect(titles()).toHaveLength(20);
    expect((screen.getByRole("button", { name: S.previous }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: S.next }));
    expect(await screen.findByText("Page 2 of 2")).toBeTruthy();
    expect(titles()).toHaveLength(5);
    expect(screen.getByTestId("address").textContent).toBe("?q=posting&page=2");
  });

  it("says when nothing matches", async () => {
    open("/opportunities/search?q=nothing");
    expect(await screen.findByText(S.none)).toBeTruthy();
  });

  it("works in Arabic", async () => {
    open("/opportunities/search", POSTINGS, "ar");
    expect(await screen.findByRole("heading", { name: ar.search.title })).toBeTruthy();
    expect(screen.getByRole("button", { name: ar.search.submit })).toBeTruthy();
    const results = await screen.findByRole("list");
    expect(within(results).getByText(ar.matches.category.strong)).toBeTruthy();
    expect(within(results).getAllByText(ar.search.not_matched)).toHaveLength(2);
  });

  it("is linked from the opportunities screen", async () => {
    open("/matches");
    expect((await screen.findByRole("link", { name: S.open })).getAttribute("href")).toBe(
      "/opportunities/search",
    );
  });
});
