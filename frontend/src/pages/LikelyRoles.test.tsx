/**
 * "Roles you fit" on the Opportunities page (M21.1): category words, skills to gain, the
 * internships of each kind, showing the rest, the empty state, and Arabic.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { RoleFit, RoleSkill } from "../api/roles";
import { i18n } from "../i18n";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.roles;

afterEach(async () => {
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

const skill = (name: string, importance: RoleSkill["importance"] = "required"): RoleSkill => ({
  skill_id: name.toLowerCase(),
  names: { en: name, fr: name, ar: name },
  importance,
});

function role(id: string, fields: Partial<RoleFit> = {}): RoleFit {
  return {
    role_id: id,
    names: { en: id, fr: id, ar: id },
    category: "partial",
    required_matched: 2,
    required_total: 4,
    self_described_only: false,
    matched: [skill("Python"), skill("Docker", "nice_to_have")],
    to_strengthen: [skill("Databases")],
    missing: [skill("Git"), skill("Linux", "nice_to_have")],
    opportunities: [],
    ...fields,
  };
}

function open(roles: RoleFit[], language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.setRoles(EMAIL, roles);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={["/matches"]}>
      <App />
    </MemoryRouter>,
  );
}

const cards = async (title: string = T.title) =>
  within(await screen.findByRole("list", { name: title }));

describe("the roles you fit", () => {
  it("says how well each fits in words, with the skills to work on", async () => {
    open([role("Backend developer", { category: "strong", self_described_only: true })]);
    const list = await cards();
    expect(list.getByText("Backend developer")).toBeTruthy();
    expect(list.getByText(en.matches.category.strong)).toBeTruthy();
    expect(list.getByText(en.matches.self_described_only)).toBeTruthy();
    expect(list.getByText("You have: Python and Docker")).toBeTruthy();
    // Required only: a nice-to-have skill isn't a gap to close first.
    expect(list.getByText("To work on: Databases and Git")).toBeTruthy();
    expect(screen.queryByText(/%/)).toBeNull();
  });

  it("links the internships of that kind", async () => {
    open([role("Backend developer", {
      opportunities: [{ id: "o1", title: "Python Intern", organization: "Learnly", category: "strong" }],
    })]);
    const link = (await cards()).getByRole("link", { name: "Python Intern" });
    expect(link.getAttribute("href")).toBe("/matches/o1");
  });

  it("shows three, then all of them", async () => {
    open(["A", "B", "C", "D"].map((id) => role(id)));
    expect((await cards()).queryByText("D")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Show all 4 roles" }));
    expect((await cards()).getByText("D")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: T.fewer }));
    expect((await cards()).queryByText("D")).toBeNull();
  });

  it("says what to do first without skills", async () => {
    open([]);
    expect(await screen.findByRole("link", { name: T.build })).toBeTruthy();
  });

  it("is translated", async () => {
    open([role("backend", { names: { en: "Backend", fr: "Backend", ar: "مطور" } })], "ar");
    expect((await cards(ar.roles.title)).getByText("مطور")).toBeTruthy();
  });
});
