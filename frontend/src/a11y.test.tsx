/**
 * Accessibility check of every main screen (M16.6) with axe-core, in English and Arabic,
 * on the pretend backend: labels, names of buttons and links, headings, landmarks, ARIA
 * use, `lang` / `dir`. Colour contrast can't be measured without a real browser (jsdom
 * draws nothing): tokens are checked in styles/contrast.test.ts, the rest by hand
 * (docs/qa/10-phone-and-accessibility.md).
 */
import { render, screen } from "@testing-library/react";
import axe from "axe-core";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";
import { i18n } from "./i18n";
import { fakeBackend } from "./test/fakeBackend";

const LOGGED_IN = [
  "/",
  "/profile",
  "/sources",
  "/skills",
  "/skills/graph",
  "/matches",
  "/report",
  "/opportunities/search",
  "/notifications",
  "/privacy",
  "/organizations",
  "/contact-requests",
  "/plan",
  "/history",
];
const LOGGED_OUT = ["/login", "/signup", "/forgot-password", "/health"];

afterEach(async () => {
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

async function violations(path: string, language: "en" | "ar", loggedIn: boolean) {
  const backend = fakeBackend();
  backend.addUser("me@example.com", "a long enough password", language);
  if (loggedIn) backend.logIn("me@example.com");
  await i18n.changeLanguage(language);
  const { container } = render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  await screen.findByRole("heading", { level: 1 });
  await new Promise((resolve) => setTimeout(resolve, 50)); // let the page's loads finish
  const result = await axe.run(container, {
    rules: { "color-contrast": { enabled: false } },
    resultTypes: ["violations"],
  });
  return result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

it("catches a real problem (the check works in this test setup)", async () => {
  const { container } = render(
    <main>
      <h1>Page</h1>
      <button type="button" />
      <input type="text" />
    </main>,
  );
  const result = await axe.run(container, { resultTypes: ["violations"] });
  expect(result.violations.map((v) => v.id).sort()).toEqual(["button-name", "label"]);
});

describe.each(["en", "ar"] as const)("accessibility in %s", (language) => {
  it.each(LOGGED_IN)("%s has no axe violations", async (path) => {
    expect(await violations(path, language, true)).toEqual([]);
  });
  it.each(LOGGED_OUT)("%s (logged out) has no axe violations", async (path) => {
    expect(await violations(path, language, false)).toEqual([]);
  });
});
