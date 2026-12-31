/**
 * Tests for the dashboard's "Your next commit" card (M19.1): the change, its repository, the
 * matches it helps with, why there is no suggestion, and Arabic.
 */
import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { CommitSuggestion, NextCommit, NoSuggestion } from "../api/nextCommit";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import fr from "../locales/fr.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.next_commit;

const TESTS: CommitSuggestion = {
  change: "tests",
  skill: { skill_id: "pytest", names: { en: "pytest", fr: "pytest", ar: "pytest" } },
  repo: { source_id: "s1", name: "me/booking-api", url: "https://github.com/me/booking-api" },
  helps: 4,
  required: 1,
  matches: 9,
  examples: [
    { id: "o1", title: "Backend intern" },
    { id: "o2", title: "Data intern" },
  ],
};

afterEach(() => vi.unstubAllGlobals());

async function card(nextCommit: NextCommit, language: "en" | "fr" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.setNextCommit(EMAIL, nextCommit);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={["/"]}>
      <App />
    </MemoryRouter>,
  );
  const texts = { en, fr, ar }[language].next_commit;
  return within(await screen.findByRole("region", { name: texts.title }));
}

describe("your next commit", () => {
  it("names the change, the repository and the matches it helps with", async () => {
    const shown = await card({ suggestion: TESTS, reason: null });
    expect(await shown.findByText("Add a few tests with pytest")).toBeTruthy();
    expect(shown.getByRole("link", { name: "me/booking-api" }).getAttribute("href")).toBe(
      "https://github.com/me/booking-api",
    );
    expect(
      shown.getByText("It closes a gap in 4 of your 9 strong and partial matches."),
    ).toBeTruthy();
    expect(shown.getByText("Matches that require it: 1")).toBeTruthy();
    expect(shown.getByRole("link", { name: "Backend intern" }).getAttribute("href")).toBe(
      "/matches/o1",
    );
    expect(shown.getByText(T.counts.tests)).toBeTruthy();
  });

  it("doesn't say that matches require it when none does", async () => {
    const shown = await card({ suggestion: { ...TESTS, required: 0 }, reason: null });
    await shown.findByText(T.counts.tests);
    expect(shown.queryByText(/require it/)).toBeNull();
  });

  it.each<[NoSuggestion, string]>([
    ["no_repos", "/sources"],
    ["repos_not_read", "/skills"],
    ["no_matches", "/matches"],
    ["no_good_matches", "/matches"],
    ["nothing", "/matches"],
  ])("says why there is none (%s) and where to go", async (reason, path) => {
    const shown = await card({ suggestion: null, reason });
    expect(await shown.findByText(T.none[reason])).toBeTruthy();
    expect(shown.getByRole("link").getAttribute("href")).toBe(path);
  });

  it("has every change's texts in the three languages", () => {
    for (const texts of [en, fr, ar]) {
      const { change, counts } = texts.next_commit;
      expect(Object.keys(change).sort()).toEqual(Object.keys(counts).sort());
    }
  });

  it("is in Arabic, with the repository's name kept as it is", async () => {
    const shown = await card({ suggestion: TESTS, reason: null }, "ar");
    const repo = await shown.findByText("me/booking-api");
    expect(repo.tagName).toBe("BDI");
    expect(shown.getByText(ar.next_commit.counts.tests)).toBeTruthy();
    expect(document.documentElement.dir).toBe("rtl");
  });
});
