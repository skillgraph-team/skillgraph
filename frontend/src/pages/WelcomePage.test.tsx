/**
 * The landing page and the first run (M16.7), with the pretend backend: a visitor sees
 * the landing page in their language; signing up leads to the steps; each step can be
 * skipped, the progress follows, and the last one builds the profile and opens it.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import { i18n } from "../i18n";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import fr from "../locales/fr.json";
import { fakeBackend } from "../test/fakeBackend";

const W = en.welcome;
const PASSWORD = "a long enough password";

afterEach(() => {
  vi.unstubAllGlobals();
});

function Address() {
  const location = useLocation();
  return <output data-testid="address">{location.pathname + location.search}</output>;
}

function start(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
      <Address />
    </MemoryRouter>,
  );
}

const address = () => screen.getByTestId("address").textContent;

describe("the landing page", () => {
  it.each([
    ["fr", fr],
    ["ar", ar],
  ] as const)("is in the visitor's language (%s)", async (language, text) => {
    await i18n.changeLanguage(language);
    fakeBackend();
    start("/");
    expect(await screen.findByRole("heading", { name: text.landing.title })).toBeTruthy();
    expect(screen.getByRole("heading", { name: text.landing.privacy_title })).toBeTruthy();
    expect(screen.getByRole("heading", { name: text.landing.problem_title })).toBeTruthy();
    // What only the student describes isn't "Demonstrated" (D-050).
    const described = screen.getByText(text.skills.group.self_described).closest("li");
    expect(described?.textContent).toContain(text.landing.self_described);
  });
});

describe("the first run", () => {
  it("follows sign-up, with skippable steps, to a built profile", async () => {
    const backend = fakeBackend();
    start("/signup");
    fireEvent.change(await screen.findByLabelText(en.auth.email), {
      target: { value: "new@example.com" },
    });
    fireEvent.change(screen.getByLabelText(en.auth.password), { target: { value: PASSWORD } });
    fireEvent.click(screen.getByRole("button", { name: en.auth.sign_up }));

    expect(await screen.findByRole("heading", { name: W.title })).toBeTruthy();
    expect(address()).toBe("/welcome");
    expect(screen.getByText("Step 1 of 3")).toBeTruthy();
    expect(screen.getByRole("heading", { name: W.cv_title })).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: W.skip }));
    expect(await screen.findByRole("heading", { name: W.github_title })).toBeTruthy();
    expect(screen.getByText("Step 2 of 3")).toBeTruthy();
    expect(address()).toBe("/welcome?step=2");

    fireEvent.click(screen.getByRole("button", { name: W.next }));
    expect(await screen.findByRole("heading", { name: W.build_title })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: W.build }));
    await vi.waitFor(() => expect(address()).toBe("/skills"));
    expect(backend.calls).toContain("POST /skills/build");
  });

  it("can be skipped entirely", async () => {
    const backend = fakeBackend();
    backend.addUser("me@example.com", PASSWORD);
    backend.logIn("me@example.com");
    start("/welcome?step=3");
    expect(await screen.findByRole("heading", { name: W.build_title })).toBeTruthy();
    fireEvent.click(screen.getByRole("link", { name: W.skip_all }));
    await vi.waitFor(() => expect(address()).toBe("/"));
  });
});
