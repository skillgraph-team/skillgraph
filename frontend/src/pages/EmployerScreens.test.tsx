/**
 * The employer and moderation screens end to end (M13.8), with the pretend backend:
 * an employer creates an organization, a platform admin verifies it, the employer submits
 * a posting, the admin rejects it with a reason, the employer sees the reason and edits
 * it, the admin publishes it, the employer withdraws it. Also: the Moderation link is only
 * for platform admins, an unverified organization can't post, and Arabic works.
 */
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const EMPLOYER = "employer@example.com";
const STAFF = "staff@example.com";
const PASSWORD = "a long enough password";
const E = en.employer;
const M = en.moderation;

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function setUp(language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMPLOYER, PASSWORD, language);
  backend.addUser(STAFF, PASSWORD, language);
  backend.makePlatformAdmin(STAFF);
  return backend;
}

function visit(backend: ReturnType<typeof fakeBackend>, email: string, path: string) {
  cleanup();
  backend.logIn(email);
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label, { exact: false }), { target: { value } });

async function createOrganization(name: string) {
  type(E.name, name);
  fireEvent.click(screen.getByRole("button", { name: E.create }));
  return screen.findByRole("heading", { name });
}

describe("employer screens", () => {
  it("takes a posting from submission to publication and withdrawal", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const backend = setUp();

    visit(backend, EMPLOYER, "/organizations");
    await screen.findByText(E.none);
    await createOrganization("Acme");
    expect(screen.getByText(new RegExp(E.unverified))).toBeTruthy();

    visit(backend, STAFF, "/moderation");
    const orgQueue = await screen.findByRole("region", { name: M.organizations });
    fireEvent.click(within(orgQueue).getByRole("button", { name: M.verify }));
    expect(await screen.findByText("Verified: Acme")).toBeTruthy();

    visit(backend, EMPLOYER, "/organizations");
    fireEvent.click(await screen.findByRole("link", { name: E.manage_postings }));
    await screen.findByRole("heading", { name: E.new_posting });
    type(E.fields.title, "Backend intern");
    type(E.fields.description, "Python and PostgreSQL.");
    fireEvent.click(screen.getByRole("button", { name: E.submit }));
    expect(await screen.findByText(E.status.pending)).toBeTruthy();

    visit(backend, STAFF, "/moderation");
    const postingQueue = await screen.findByRole("region", { name: M.postings });
    expect(within(postingQueue).getByText("Python and PostgreSQL.")).toBeTruthy();
    fireEvent.change(within(postingQueue).getByLabelText(M.reason), {
      target: { value: "incomplete" },
    });
    fireEvent.click(within(postingQueue).getByRole("button", { name: M.reject }));
    expect(await screen.findByText("Rejected: Backend intern")).toBeTruthy();
    expect(await screen.findByText(M.no_postings)).toBeTruthy();

    visit(backend, EMPLOYER, "/organizations/org-1/postings");
    expect(await screen.findByText("Rejected: incomplete")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: E.edit }));
    await screen.findByRole("heading", { name: E.edit_posting });
    type(E.fields.description, "Python, PostgreSQL and Git. Final-year students.");
    fireEvent.click(screen.getByRole("button", { name: E.save }));
    expect(await screen.findByText(E.status.pending)).toBeTruthy();

    visit(backend, STAFF, "/moderation");
    fireEvent.click(await screen.findByRole("button", { name: M.approve }));
    expect(await screen.findByText("Published: Backend intern")).toBeTruthy();

    visit(backend, EMPLOYER, "/organizations/org-1/postings");
    expect(await screen.findByText(E.status.approved)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: E.withdraw }));
    expect(await screen.findByText(E.status.withdrawn)).toBeTruthy();
    expect(screen.queryByRole("button", { name: E.edit })).toBeNull();
    expect(backend.organizations.postings[0]?.status).toBe("withdrawn");
  });

  it("explains that an unverified organization can't post yet", async () => {
    const backend = setUp();
    visit(backend, EMPLOYER, "/organizations");
    await screen.findByText(E.none);
    await createOrganization("Acme");
    fireEvent.click(screen.getByRole("link", { name: E.manage_postings }));
    expect(await screen.findByText(E.cannot_post)).toBeTruthy();
    expect(screen.queryByRole("heading", { name: E.new_posting })).toBeNull();
  });

  it("shows Moderation in the menu only to platform admins", async () => {
    const backend = setUp();
    visit(backend, EMPLOYER, "/organizations");
    await screen.findByText(E.none);
    expect(screen.getByRole("link", { name: en.nav.organizations })).toBeTruthy();
    expect(screen.queryByRole("link", { name: en.nav.moderation })).toBeNull();

    visit(backend, STAFF, "/moderation");
    expect(await screen.findByRole("link", { name: en.nav.moderation })).toBeTruthy();
  });

  it("refuses the moderation screen to anyone else", async () => {
    const backend = setUp();
    visit(backend, EMPLOYER, "/moderation");
    expect(await screen.findByText(en.errors.not_allowed)).toBeTruthy();
  });

  it("works in Arabic", async () => {
    const backend = setUp("ar");
    visit(backend, EMPLOYER, "/organizations");
    expect(await screen.findByRole("heading", { name: ar.employer.title })).toBeTruthy();
    fireEvent.change(screen.getByLabelText(ar.employer.name, { exact: false }), {
      target: { value: "شركة أكمي" },
    });
    fireEvent.click(screen.getByRole("button", { name: ar.employer.create }));
    expect(await screen.findByRole("heading", { name: "شركة أكمي" })).toBeTruthy();
    expect(screen.getByText(new RegExp(ar.employer.unverified))).toBeTruthy();

    visit(backend, STAFF, "/moderation");
    expect(await screen.findByRole("heading", { name: ar.moderation.title })).toBeTruthy();
    fireEvent.click(await screen.findByRole("button", { name: ar.moderation.verify }));
    expect(await screen.findByText(ar.moderation.no_organizations)).toBeTruthy();
  });
});
