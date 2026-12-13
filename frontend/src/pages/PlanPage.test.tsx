/**
 * Plan and usage (M16.3) with the pretend backend: the free plan's limits with what's used
 * and when it resets, a reached limit marked, redeeming a code turns it premium at once,
 * wrong or reused codes are explained; Arabic too.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const P = en.plan;
const EMAIL = "me@example.com";

afterEach(() => {
  vi.unstubAllGlobals();
});

function open(language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.logIn(EMAIL);
  backend.plans.addCode("SG-7KQ2-M9XD");
  render(
    <MemoryRouter initialEntries={["/plan"]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

async function redeem(code: string) {
  fireEvent.change(await screen.findByLabelText(P.code_label), { target: { value: code } });
  fireEvent.click(screen.getByRole("button", { name: P.redeem }));
}

describe("plan page", () => {
  it("shows the free plan's limits, what's used and when they reset", async () => {
    open();
    const runs = await screen.findByRole("row", { name: new RegExp(P.limit.agent_runs_per_week) });
    expect(within(runs).getByText(/3 of 3/)).toBeTruthy();
    expect(within(runs).getByText(P.reached)).toBeTruthy();
    expect(within(runs).getByText("December 14, 2026")).toBeTruthy();
    const documents = screen.getByRole("row", { name: new RegExp(P.limit.documents) });
    expect(within(documents).getByText(P.never_resets)).toBeTruthy();
    expect(screen.getByText(P.name.free)).toBeTruthy();
    const menu = screen.getByRole("navigation", { name: en.nav.label });
    expect(within(menu).getByRole("link", { name: en.nav.plan })).toBeTruthy();
  });

  it("upgrades with a code, and the limits rise at once", async () => {
    open();
    await redeem("SG-7KQ2-M9XD");
    expect(await screen.findByRole("status")).toHaveProperty("textContent", P.redeemed);
    expect(screen.getByText(P.name.premium)).toBeTruthy();
    expect(screen.getByText(/3 of 30/)).toBeTruthy();
    expect(screen.queryByText(P.reached)).toBeNull();
  });

  it("explains a wrong or reused code", async () => {
    open();
    await redeem("SG-NOPE-NOPE");
    expect((await screen.findByRole("alert")).textContent).toBe(en.errors.code_not_found);
    await redeem("SG-7KQ2-M9XD");
    await screen.findByRole("status");
    await redeem("SG-7KQ2-M9XD");
    expect((await screen.findByRole("alert")).textContent).toBe(en.errors.code_already_redeemed);
  });

  it("works in Arabic, right to left", async () => {
    open("ar");
    expect(await screen.findByRole("heading", { level: 1, name: ar.plan.title })).toBeTruthy();
    expect(await screen.findByText(ar.plan.limit.documents)).toBeTruthy();
    expect(document.documentElement.dir).toBe("rtl");
  });
});
