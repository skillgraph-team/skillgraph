/**
 * The institution dashboard (M15.5) with the pretend backend: figures with hidden counts
 * shown as "too few students", filters kept in the page address and sent to the API, a
 * withheld group, training suggestions (the AI's and the rules' version), cohort codes,
 * CSV and PDF export, Arabic, and the link from Organizations.
 */
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Analytics, Training } from "../api/institutions";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const STAFF = "staff@uni.example";
const D = en.institution_dashboard;

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const names = (en: string, ar: string) => ({ en, fr: en, ar });
const FIGURES: Analytics = {
  cohort_id: null,
  students: 21,
  withheld: false,
  skills: [
    { skill_id: "git", names: names("Git", "جيت"), total: 21, claimed: null, demonstrated: 11, assessed: null },
    { skill_id: "python", names: names("Python", "بايثون"), total: 12, claimed: 12, demonstrated: null, assessed: null },
  ],
  gaps: [
    {
      posting_id: "p1",
      title: "Data intern",
      skills: [
        { skill_id: "docker", names: names("Docker", "دوكر"), importance: "required", matched: null, to_strengthen: null, missing: 21 },
      ],
    },
  ],
};
const TRAINING: Training = {
  withheld: false,
  students: 21,
  explained_by: "agent",
  suggestions: [
    {
      skill_id: "docker", priority: 1, written_by: "agent",
      suggestion: "Run a two-session Docker lab.", why: "21 of 21 students have no Docker.",
      figures: { skill_id: "docker", name: "Docker", missing: 21, to_strengthen: null, postings_asking: 1 },
      resources: [{ id: "r1", title: "Docker: Get started", url: "https://docs.docker.com/get-started/", type: "docs", language: "en" }],
    },
    {
      skill_id: "python", priority: 2, written_by: "rules", suggestion: null, why: null,
      figures: { skill_id: "python", name: "Python", missing: null, to_strengthen: 12, postings_asking: 1 },
      resources: [],
    },
  ],
};

function Address() {
  return <output data-testid="address">{useLocation().search}</output>;
}

function visit(backend: ReturnType<typeof fakeBackend>, path: string) {
  cleanup();
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
      <Address />
    </MemoryRouter>,
  );
  return backend;
}

/** A verified university run by STAFF, with the figures above. Opens its dashboard. */
async function setUp(language: "en" | "ar" = "en", figures: Analytics = FIGURES) {
  const backend = fakeBackend();
  backend.addUser(STAFF, "a long enough password", language);
  backend.logIn(STAFF);
  backend.setSearchPostings([
    { id: "p1", title: "Data intern", organization: "Acme", kind: "internship", location: null,
      language: "en", url: null, posted_on: null, work_mode: "on_site", category: null, skills: [] },
  ]);
  const label = language === "ar" ? ar.employer : en.employer;
  visit(backend, "/organizations");
  await screen.findByText(label.none);
  fireEvent.change(screen.getByLabelText(label.name, { exact: false }), { target: { value: "Université" } });
  fireEvent.change(screen.getByLabelText(label.kind_label), { target: { value: "university" } });
  fireEvent.click(screen.getByRole("button", { name: label.create }));
  await screen.findByRole("heading", { name: "Université" });
  const [org] = backend.organizations.organizations;
  if (org) org.verified = true;
  backend.organizations.cohorts.set("org-1", [
    { id: "cohort-a", name: "M2 Informatique", code: "ABCD2345", closed: false, created_at: "2026-12-01", linked: 21 },
  ]);
  backend.organizations.institution.analytics = figures;
  backend.organizations.institution.training = TRAINING;
  visit(backend, "/organizations/org-1/dashboard");
  return backend;
}

describe("InstitutionDashboardPage", () => {
  it("shows the figures, with hidden counts as words", async () => {
    await setUp();
    expect(await screen.findByText("21 students")).toBeTruthy();
    const skills = screen.getByRole("table", { name: D.skills_title });
    const git = within(skills).getByRole("row", { name: /Git/ });
    expect(within(git).getAllByText(D.too_few)).toHaveLength(2);
    expect(within(git).getByText("11")).toBeTruthy();
    const gaps = screen.getByRole("table", { name: "Gaps for Data intern" });
    expect(within(gaps).getByRole("row", { name: /Docker/ }).textContent).toContain("21");
    expect(screen.getByText(D.hidden)).toBeTruthy(); // the chart's legend
  });

  it("keeps the filters in the address and sends them", async () => {
    const backend = await setUp();
    await screen.findByText("21 students");
    fireEvent.change(screen.getByLabelText(D.cohort), { target: { value: "cohort-a" } });
    fireEvent.click(screen.getByRole("checkbox", { name: /Data intern/ }));
    fireEvent.click(screen.getByRole("button", { name: D.show }));
    expect(await screen.findByTestId("address")).toBeTruthy();
    expect(screen.getByTestId("address").textContent).toBe("?cohort=cohort-a&posting=p1");
    expect(backend.calls).toContain(
      "GET /organizations/org-1/analytics?cohort_id=cohort-a&posting_id=p1",
    );
  });

  it("says when a group is too small", async () => {
    await setUp("en", { cohort_id: "cohort-a", students: null, withheld: true, skills: [], gaps: [] });
    expect(await screen.findByText(D.withheld)).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("shows training suggestions, the AI's and the figures-only ones", async () => {
    const backend = await setUp();
    await screen.findByText("21 students");
    expect(screen.getByText(D.training_needs_postings)).toBeTruthy();
    visit(backend, "/organizations/org-1/dashboard?posting=p1");
    fireEvent.click(await screen.findByRole("button", { name: D.suggest }));
    expect(await screen.findByText("Run a two-session Docker lab.")).toBeTruthy();
    expect(screen.getByText("21 of 21 students have no Docker.")).toBeTruthy();
    expect(screen.getByText(D.figures_only)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Docker: Get started" }).getAttribute("href")).toBe(
      "https://docs.docker.com/get-started/",
    );
  });

  it("exports CSV and prints", async () => {
    await setUp();
    await screen.findByText("21 students");
    let saved: Blob | null = null;
    vi.stubGlobal("URL", Object.assign(URL, {
      createObjectURL: (blob: Blob) => {
        saved = blob;
        return "blob:dashboard";
      },
      revokeObjectURL: () => undefined,
    }));
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    fireEvent.click(screen.getByRole("button", { name: D.export_csv }));
    expect(click).toHaveBeenCalled();
    const text = await new Promise<string>((resolve) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.readAsText(saved as unknown as Blob);
    });
    expect(text).toContain("Git,21,too few students,11,too few students");
    const print = vi.spyOn(window, "print").mockImplementation(() => undefined);
    fireEvent.click(screen.getByRole("button", { name: D.export_pdf }));
    expect(print).toHaveBeenCalled();
  });

  it("lists invite codes and creates one", async () => {
    await setUp();
    expect(await screen.findByText("ABCD2345")).toBeTruthy();
    expect(screen.getByText("Linked: 21")).toBeTruthy();
    fireEvent.change(screen.getByLabelText(D.cohort_name, { exact: false }), {
      target: { value: "L3 2027" },
    });
    fireEvent.click(screen.getByRole("button", { name: D.create_cohort }));
    const codes = screen.getByRole("region", { name: D.cohorts_title });
    expect(await within(codes).findByText("L3 2027")).toBeTruthy();
  });

  it("works in Arabic", async () => {
    await setUp("ar");
    expect(await screen.findByText("عدد الطلاب: 21")).toBeTruthy();
    expect(screen.getAllByText(ar.institution_dashboard.too_few).length).toBeGreaterThan(0);
    expect(screen.getByRole("row", { name: /جيت/ })).toBeTruthy();
  });
});
