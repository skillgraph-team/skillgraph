/**
 * Tests for repos on the sources page (M18.4): adding a team repo by name with each of its
 * errors, what the list says about each repo, and deleting one.
 */
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { RepoFacts, SourceSummary } from "../api/sources";
import { i18n } from "../i18n";
import type { Language } from "../i18n/languages";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import fr from "../locales/fr.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";
const T = en.sources;
const TEAM_REPO = "team/shop";

afterEach(async () => {
  cleanup();
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

const FACTS: RepoFacts = {
  added_by_user: false,
  owned: true,
  is_fork: false,
  commits: { by_user: 12, total: 40 },
  code_files: 9,
  code_files_by_user: 4,
  ai_credit: { commits_checked: 40, commits_credited: 0, tools: [] },
};

function repo(facts: Partial<RepoFacts> = {}): SourceSummary {
  return {
    id: "repo-1",
    kind: "github_repo",
    title: "me/shop",
    language: "en",
    url: "https://github.com/me/shop",
    repo: { ...FACTS, ...facts },
    created_at: "2026-12-20T09:00:00Z",
  };
}

async function open(sources: SourceSummary[] = [], language: Language = "en", oldConsent = "") {
  const texts = { en, fr, ar }[language].sources;
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  for (const source of sources) backend.addSource(EMAIL, source);
  if (oldConsent) backend.setOldGitHubConsent(EMAIL, oldConsent);
  backend.logIn(EMAIL);
  await i18n.changeLanguage(language);
  render(
    <MemoryRouter initialEntries={["/sources"]}>
      <App />
    </MemoryRouter>,
  );
  await screen.findByRole("heading", { name: texts.title });
  return backend;
}

const region = (name: string) => within(screen.getByRole("region", { name }));
const github = () => region(T.github.title);

/** Consent given and the own username imported: the state in which a team repo can be added. */
async function openAfterImport() {
  const backend = await open();
  fireEvent.click(await github().findByRole("button", { name: T.github.consent.allow }));
  fireEvent.change(await github().findByLabelText(T.github.username), {
    target: { value: "me" },
  });
  expect(github().queryByLabelText(T.github.add_repo.label)).toBeNull();
  fireEvent.click(github().getByRole("button", { name: T.github.import }));
  await github().findByLabelText(T.github.add_repo.label);
  return backend;
}

function addRepo(name: string) {
  fireEvent.change(github().getByLabelText(T.github.add_repo.label), { target: { value: name } });
  fireEvent.click(github().getByRole("button", { name: T.github.add_repo.add }));
}

/** The list's one entry, as one line of text. */
async function entryText(title = "me/shop", listTitle = T.list.title) {
  const link = await region(listTitle).findByRole("link", { name: title });
  return (link.closest("li")?.textContent ?? "").replace(/\s+/g, " ");
}

describe("adding a team repo", () => {
  it("adds it to the list and says what to do next", async () => {
    const backend = await openAfterImport();
    const input = github().getByLabelText(T.github.add_repo.label);
    expect(input.getAttribute("dir")).toBe("ltr");
    expect(document.getElementById(input.getAttribute("aria-describedby")!)?.textContent).toBe(
      T.github.add_repo.hint,
    );

    addRepo(`  ${TEAM_REPO} `);

    const done = await github().findByText(/Next, build your profile/);
    expect(done.textContent).toContain(TEAM_REPO);
    expect(await entryText(TEAM_REPO)).toContain(T.repo.team);
    expect(backend.sources(EMAIL).map((source) => source.title)).toContain(TEAM_REPO);
    expect((input as HTMLInputElement).value).toBe("");
  });

  it("asks for a name before calling the backend", async () => {
    const backend = await openAfterImport();

    addRepo("  ");

    expect(github().getByRole("alert").textContent).toBe(en.errors.github_repo_name_invalid);
    expect(backend.calls).not.toContain("POST /sources/github/repo");
  });

  it.each([
    [422, "github_repo_name_invalid"],
    [403, "github_consent_required"],
    [409, "github_username_required"],
    [409, "github_repo_limit_reached"],
    [404, "github_repo_not_found"],
    [422, "github_repo_is_fork"],
    [422, "github_repo_no_commits"],
    [429, "github_rate_limited"],
    [502, "github_unavailable"],
  ] as const)("explains %s %s and keeps what was typed", async (status, code) => {
    const backend = await openAfterImport();
    backend.answerNextWith(status, { detail: { code } });

    addRepo(TEAM_REPO);

    expect((await github().findByRole("alert")).textContent).toBe(en.errors[code]);
    const input = github().getByLabelText(T.github.add_repo.label) as HTMLInputElement;
    expect(input.value).toBe(TEAM_REPO);
  });

  it("isn't offered any more once consent is withdrawn", async () => {
    await openAfterImport();
    fireEvent.click(github().getByRole("button", { name: T.github.withdraw }));
    fireEvent.click(github().getByRole("button", { name: T.github.withdraw_yes }));

    await github().findByText(T.github.consent.what);
    expect(github().queryByLabelText(T.github.add_repo.label)).toBeNull();
  });
});

describe("the consent text", () => {
  it("says what is read, what goes to the AI model and what employers see", async () => {
    await open();
    await github().findByText(T.github.consent.what);
    for (const part of ["commits", "ai", "employers", "public", "withdraw"] as const) {
      expect(github().getByText(T.github.consent[part])).toBeTruthy();
    }
    // Never agreed: nothing changed, and nothing to withdraw.
    expect(github().queryByText(T.github.consent.changed)).toBeNull();
    expect(github().queryByRole("button", { name: T.github.withdraw })).toBeNull();
  });

  it("agreed to in an older version: says what's new, and Allow brings the import back", async () => {
    const backend = await open([repo()], "en", "me");
    expect(await github().findByText(T.github.consent.changed)).toBeTruthy();
    expect(github().getByText(T.github.consent.ai)).toBeTruthy();
    expect(github().queryByLabelText(T.github.username)).toBeNull();
    expect(backend.sources(EMAIL)).toHaveLength(1);

    fireEvent.click(github().getByRole("button", { name: T.github.consent.allow }));

    const username = (await github().findByLabelText(T.github.username)) as HTMLInputElement;
    expect(username.value).toBe("me");
    expect(github().queryByText(T.github.consent.changed)).toBeNull();
  });

  it("agreed to in an older version: can still be withdrawn", async () => {
    const backend = await open([repo()], "en", "me");
    fireEvent.click(await github().findByRole("button", { name: T.github.withdraw }));
    expect(github().getByText(T.github.also_cleared)).toBeTruthy();
    fireEvent.click(github().getByRole("button", { name: T.github.withdraw_yes }));

    await waitFor(() => expect(backend.sources(EMAIL)).toEqual([]));
    await waitFor(() => expect(github().queryByText(T.github.consent.changed)).toBeNull());
  });
});

describe("importing another username", () => {
  const importName = (name: string) => {
    fireEvent.change(github().getByLabelText(T.github.username), { target: { value: name } });
    fireEvent.click(github().getByRole("button", { name: T.github.import }));
  };
  const imports = (calls: string[]) => calls.filter((c) => c === "POST /sources/github").length;

  it("asks first, and says what is cleared", async () => {
    const backend = await openAfterImport();
    importName("someone-else");

    expect(github().getByText(/^Replace me with someone-else\?/)).toBeTruthy();
    expect(github().getByText(T.github.also_cleared)).toBeTruthy();
    expect(imports(backend.calls)).toBe(1);

    fireEvent.click(github().getByRole("button", { name: T.github.username_yes }));
    await region(T.list.title).findByText("someone-else/notes");
    expect(imports(backend.calls)).toBe(2);
  });

  it("cancelled: nothing is imported", async () => {
    const backend = await openAfterImport();
    importName("someone-else");
    fireEvent.click(github().getByRole("button", { name: en.profile.cancel }));
    expect(github().queryByText(T.github.also_cleared)).toBeNull();
    expect(imports(backend.calls)).toBe(1);
  });

  it("doesn't ask for the same name, whatever its capitals", async () => {
    const backend = await openAfterImport();
    importName("ME");
    await waitFor(() => expect(imports(backend.calls)).toBe(2));
    expect(github().queryByText(T.github.also_cleared)).toBeNull();
  });
});

describe("what the list says about a repo", () => {
  it("of the user's own: whose, commits and code files", async () => {
    await open([repo()]);
    const text = await entryText();
    expect(text).toContain(T.repo.own);
    expect(text).toContain("Your commits: 12 of 40");
    expect(text).toContain("Code files read: 9 (yours: 4)");
    expect(text).not.toContain("AI tools");
  });

  it("of a team", async () => {
    await open([repo({ added_by_user: true, owned: false })]);
    const text = await entryText();
    expect(text).toContain(T.repo.team);
    expect(text).not.toContain(T.repo.own);
  });

  it("a fork: only that its code isn't read", async () => {
    await open([repo({ is_fork: true, commits: null, code_files: 0, code_files_by_user: 0 })]);
    const text = await entryText();
    expect(text).toContain(T.repo.fork);
    expect(text).not.toContain("Code files read");
  });

  it("read before code was: import again", async () => {
    await open([repo({ commits: null, code_files: null, code_files_by_user: null, ai_credit: null })]);
    const text = await entryText();
    expect(text).toContain(T.repo.code_not_read);
    expect(text).not.toContain("Code files read");
    expect(text).not.toContain("Your commits");
  });

  it("AI credit as plain information", async () => {
    const credit = { commits_checked: 40, commits_credited: 3, tools: ["Claude", "GitHub Copilot"] };
    await open([repo({ ai_credit: credit })]);
    expect(await entryText()).toContain(
      "AI tools credited in your last commits: 3 of 40 (Claude, GitHub Copilot). This doesn't change your skills.",
    );
    expect(region(T.list.title).queryByRole("alert")).toBeNull();
  });

  // "Label: number" needs no plural forms, so it is right for 1, 2, 3 and 11 in Arabic too.
  it.each([
    ["en", 1, "Your commits: 1 of 1"],
    ["fr", 1, "Vos commits : 1 sur 1"],
    ["ar", 1, "إيداعات صاحب الحساب: 1 من 1"],
    ["ar", 2, "إيداعات صاحب الحساب: 2 من 2"],
    ["ar", 11, "إيداعات صاحب الحساب: 11 من 11"],
  ] as const)("in %s with %i", async (language, count, expected) => {
    await open([repo({ commits: { by_user: count, total: count } })], language);
    const listTitle = { en, fr, ar }[language].sources.list.title;
    expect(await entryText("me/shop", listTitle)).toContain(expected);
  });
});

describe("deleting a repo", () => {
  it("warns that one of the user's own can come back", async () => {
    await open([repo()]);
    fireEvent.click(await region(T.list.title).findByRole("button", { name: "Delete me/shop" }));
    expect(region(T.list.title).getByText(T.list.confirm_delete_own_repo)).toBeTruthy();
    expect(region(T.list.title).getByText(T.github.also_cleared)).toBeTruthy();
  });

  it("asks the usual question for a team repo, and removes it", async () => {
    const backend = await open([repo({ added_by_user: true, owned: false })]);
    fireEvent.click(await region(T.list.title).findByRole("button", { name: "Delete me/shop" }));
    expect(region(T.list.title).getByText(T.list.confirm_delete)).toBeTruthy();
    expect(region(T.list.title).getByText(T.github.also_cleared)).toBeTruthy();
    fireEvent.click(region(T.list.title).getByRole("button", { name: en.profile.delete_yes }));
    await waitFor(() => expect(backend.sources(EMAIL)).toEqual([]));
  });

  it("doesn't mention the AI's texts for a CV, whose deletion clears none", async () => {
    await open([{ ...repo(), kind: "cv", title: "cv.pdf", url: null, repo: null }]);
    fireEvent.click(await region(T.list.title).findByRole("button", { name: "Delete cv.pdf" }));
    expect(region(T.list.title).getByText(T.list.confirm_delete)).toBeTruthy();
    expect(region(T.list.title).queryByText(T.github.also_cleared)).toBeNull();
  });
});
