/**
 * What a student sees of a person's confirmation (M11.12): "Assessed · confirmed by
 * <organization> · <month year>" in their skill's evidence (en and ar), and the switch for
 * showing their self-test attempts, which saves at once.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Skill } from "../api/skills";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMAIL = "me@example.com";

afterEach(() => {
  vi.unstubAllGlobals();
});

const ASSESSED: Skill = {
  id: "us-python",
  skill_id: "python",
  names: { en: "Python", fr: "Python", ar: "بايثون" },
  category: "language",
  status: "assessed",
  confidence: "medium",
  reason: { code: "assessment_confirmed", evidence_id: "e1" },
  hidden: false,
  disputed: false,
  note: null,
  produced_by: "rules",
  agent_run_id: null,
  agent_language: null,
  code_check: null,
  supported_by_cv_only: false,
  repos: "none",
  evidence: [
    {
      id: "e1",
      source_id: "s1",
      type: "assessment",
      quote: "Acme",
      location: { confirmed: true, organization: "Acme", confirmed_at: "2026-12-12T10:00:00Z" },
      language: "other",
      judgement: "supports",
      reason_code: "assessment_confirmed",
      explanation: null,
    },
  ],
};

function open(path: string, language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.setSkills(EMAIL, [ASSESSED]);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

describe("a person's confirmation", () => {
  it("reads as assessed, confirmed by the organization, with the month", async () => {
    open("/skills");
    fireEvent.click(await screen.findByRole("button", { name: /Python/ }));
    expect(
      await screen.findByText("Assessed · confirmed by Acme · December 2026"),
    ).toBeTruthy();
    expect(screen.getAllByText(en.evidence.reason.assessment_confirmed).length).toBeGreaterThan(0);
  });

  it("is translated in Arabic", async () => {
    open("/skills", "ar");
    fireEvent.click(await screen.findByRole("button", { name: /بايثون/ }));
    expect(await screen.findByText(/مُقيَّمة · أكّدتها Acme ·/)).toBeTruthy();
  });

  it("lets the student show or hide their self-test attempts", async () => {
    const backend = open("/profile");
    const box = await screen.findByRole("checkbox", { name: en.attempts_sharing.label });
    expect((box as HTMLInputElement).checked).toBe(false);
    fireEvent.click(box);
    await vi.waitFor(() => expect((box as HTMLInputElement).checked).toBe(true));
    expect(backend.calls).toContain("PUT /profile/attempts-sharing");
    expect(ar.attempts_sharing.label).toBeTruthy();
  });
});
