/**
 * Recruiter screens (M14.6) with the pretend backend, the demo scenario: a verified
 * employer picks skills by name, searches, opens a card (evidence summaries, no names),
 * sends a contact request, sees it waiting and then accepted with the contact details,
 * and compares two candidates against a posting (in the order picked; the agent's text
 * or the rules' summary). Also: links only for verified employers, an unknown skill, a
 * code that no longer resolves, a second request refused, and Arabic. A demonstrated skill
 * only the candidate describes says so everywhere, unless they haven't agreed to share it.
 */
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { Posting } from "../api/organizations";
import type { CandidateCard, Comparison } from "../api/recruiting";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import fr from "../locales/fr.json";
import { fakeBackend } from "../test/fakeBackend";

const R = en.recruiting;
const EMAIL = "recruiter@example.com";

afterEach(() => {
  vi.unstubAllGlobals();
});

const PYTHON = { skill_id: "python", names: { en: "Python", fr: "Python", ar: "بايثون" } };
const SQL = { skill_id: "sql", names: { en: "SQL", fr: "SQL", ar: "إس كيو إل" } };

const ANA: CandidateCard = {
  code: "C-AAAA111111",
  level: "skills_with_evidence",
  studies: [{ degree: "Licence", field_of_study: "Computer science" }],
  skills: [{ ...PYTHON, status: "demonstrated", confidence: "high", self_described: false,
    evidence: [{ kind: "github_repo", month: "2026-03", reason_code: "code_uses_skill" }] }],
};
const BOB: CandidateCard = {
  code: "C-BBBB222222", level: "skills", studies: [],
  skills: [{ ...PYTHON, status: "claimed", confidence: "low", self_described: true, evidence: [] }],
};

/** The same skills in a comparison: shown by code, only described, claimed, missing. */
const CODED = { status: "demonstrated", self_described: false } as const;
const DESCRIBED = { status: "demonstrated", self_described: true } as const;
const CLAIMED = { status: "claimed", self_described: true } as const;
const MISSING = { status: null, self_described: null } as const;

const COMPARISON: Comparison = {
  posting: { id: "p1", title: "Backend intern", organization: "Acme" },
  candidates: [
    { code: BOB.code, level: "skills", category: "partial", level_fits: null,
      explained_by: "rules", headline: null, explanation: null, next_step: null,
      rules_explanation: [{ code: "summary_partial",
        data: { required_matched: 1, required_total: 2, nice_matched: 0, nice_total: 1 } }],
      matched: [{ ...PYTHON, ...CLAIMED }], covered_by_alternative: [], to_strengthen: [],
      missing: [{ ...SQL, ...MISSING }] },
    { code: ANA.code, level: "skills_with_evidence", category: "strong", level_fits: "yes",
      explained_by: "agent", headline: "Solid Python backed by code",
      explanation: "The candidate's repositories use Python for a web API.",
      next_step: "Ask about SQL in an interview.", rules_explanation: [],
      matched: [{ ...PYTHON, ...CODED }, { ...SQL, ...CODED }], covered_by_alternative: [], to_strengthen: [], missing: [] },
  ],
};

function setUp(language: "en" | "fr" | "ar" = "en", verified = true) {
  const backend = fakeBackend();
  const user = backend.addUser(EMAIL, "a long enough password", language);
  backend.logIn(EMAIL);
  backend.organizations.handle("POST", "/organizations", { name: "Acme", kind: "employer" }, user);
  const org = backend.organizations.organizations[0];
  if (!org) throw new Error("no organization");
  org.verified = verified;
  const posting: Posting = {
    id: "p1", organization_id: org.id, organization: "Acme", title: "Backend intern",
    kind: "internship", description: "Python and SQL.", language: "en", location: null,
    url: null, posted_on: null, closes_on: null, status: "approved", rejection_reason: null,
    created_at: "2026-12-01T00:00:00Z",
  };
  backend.organizations.postings.push(posting);
  backend.recruiting.setCatalog([PYTHON, SQL]);
  backend.recruiting.setCandidates([ANA, BOB]);
  backend.recruiting.setComparison(COMPARISON);
  return { backend, orgId: org.id };
}

function visit(path: string) {
  cleanup();
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

async function searchFor(skillName: string, labels = R) {
  const field = await screen.findByLabelText(labels.skill_label);
  await vi.waitFor(() => expect(document.querySelectorAll("datalist option").length).toBe(2));
  fireEvent.change(field, { target: { value: skillName } });
  fireEvent.click(screen.getByRole("button", { name: labels.add }));
  fireEvent.click(screen.getByRole("button", { name: labels.search }));
}

describe("recruiter screens", () => {
  it("links to the search from a verified employer only", async () => {
    setUp();
    visit("/organizations");
    expect(await screen.findByRole("link", { name: R.find })).toBeTruthy();

    setUp("en", false);
    visit("/organizations");
    await screen.findByRole("heading", { name: "Acme" });
    expect(screen.queryByRole("link", { name: R.find })).toBeNull();
  });

  it("searches by skill name, opens a card and sends a contact request", async () => {
    const { backend, orgId } = setUp();
    visit(`/organizations/${orgId}/candidates`);
    await searchFor("python");

    expect(await screen.findByText("Candidates found: 2")).toBeTruthy();
    expect(backend.calls).toContain(
      `GET /organizations/${orgId}/candidates?skill=python&min_status=claimed&min_confidence=low`,
    );
    const ana = screen.getByRole("heading", { name: `Candidate ${ANA.code}` }).closest("li");
    expect(within(ana as HTMLElement).getByText(en.skills.status.demonstrated)).toBeTruthy();
    expect(within(ana as HTMLElement).getByText(/Licence, Computer science/)).toBeTruthy();

    fireEvent.click(within(ana as HTMLElement).getByRole("link", { name: R.open }));
    expect(await screen.findByText(
      `GitHub repository, March 2026: ${R.reason.code_uses_skill}`,
    )).toBeTruthy();
    expect(screen.getByRole("link", { name: R.back }).getAttribute("href")).toContain(
      "skill=python",
    );

    fireEvent.change(screen.getByLabelText(R.message, { exact: false }), {
      target: { value: "We'd like to talk about our backend internship." },
    });
    fireEvent.change(screen.getByLabelText(R.about_posting), { target: { value: "p1" } });
    fireEvent.click(screen.getByRole("button", { name: R.send }));
    expect(await screen.findByText(R.sent)).toBeTruthy();
    expect(backend.bodies.at(-1)).toEqual({
      message: "We'd like to talk about our backend internship.",
      opportunity_id: "p1",
    });
  });

  it("refuses a second request while one is waiting", async () => {
    const { orgId } = setUp();
    for (let i = 0; i < 2; i++) {
      visit(`/organizations/${orgId}/candidates/${BOB.code}`);
      fireEvent.change(await screen.findByLabelText(R.message, { exact: false }), {
        target: { value: "Hello" },
      });
      fireEvent.click(screen.getByRole("button", { name: R.send }));
    }
    expect((await screen.findByRole("alert")).textContent).toBe(en.errors.already_requested);
    expect(screen.getByText(R.skills_only)).toBeTruthy();
  });

  it("shows sent requests waiting, then accepted with the details", async () => {
    const { backend, orgId } = setUp();
    visit(`/organizations/${orgId}/candidates/${ANA.code}`);
    fireEvent.change(await screen.findByLabelText(R.message, { exact: false }), {
      target: { value: "Hello" },
    });
    fireEvent.click(screen.getByRole("button", { name: R.send }));
    fireEvent.click(await screen.findByRole("link", { name: R.sent_link }));
    expect(await screen.findByText(R.status.pending)).toBeTruthy();

    const [sent] = backend.recruiting.sent;
    if (!sent) throw new Error("nothing sent");
    sent.status = "accepted";
    sent.contact = { name: "Ana", email: "ana@example.com", github: "ana-dev" };
    visit(`/organizations/${orgId}/contacts`);
    expect(await screen.findByText(R.status.accepted)).toBeTruthy();
    expect(screen.getByRole("link", { name: "ana@example.com" }).getAttribute("href")).toBe(
      "mailto:ana@example.com",
    );
    expect(screen.getByRole("link", { name: "ana-dev" })).toBeTruthy();
  });

  it("says when a skill isn't in the list, or a code no longer resolves", async () => {
    const { orgId } = setUp();
    visit(`/organizations/${orgId}/candidates`);
    await searchFor("Cobol");
    expect(await screen.findByText(R.unknown_skill)).toBeTruthy();

    visit(`/organizations/${orgId}/candidates/C-GONE000000`);
    expect((await screen.findByRole("alert")).textContent).toBe(en.errors.candidate_not_found);
  });

  it("compares two candidates in the order picked", async () => {
    const { backend, orgId } = setUp();
    visit(`/organizations/${orgId}/candidates`);
    await searchFor("Python");
    fireEvent.click(await screen.findByRole("checkbox", { name: `Add ${BOB.code} to the comparison` }));
    const compare = screen.getByRole("button", { name: R.compare });
    expect((compare as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox", { name: `Add ${ANA.code} to the comparison` }));
    fireEvent.click(compare);

    expect(await screen.findByText("Against: Backend intern")).toBeTruthy();
    expect(backend.bodies.at(-1)).toEqual({
      posting_id: "p1", codes: [BOB.code, ANA.code], language: "en",
    });
    const headings = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(headings).toEqual([`Candidate ${BOB.code}`, `Candidate ${ANA.code}`]);
    expect(screen.getByText(R.by_rules)).toBeTruthy();
    expect(screen.getByText(/Required skills matched: 1 of 2/)).toBeTruthy();
    expect(screen.getByText("Solid Python backed by code")).toBeTruthy();
    expect(screen.getByText("Suggested next step: Ask about SQL in an interview.")).toBeTruthy();
    expect(screen.getByText(R.level_fits.yes)).toBeTruthy();
    expect(screen.getByText("Python and SQL")).toBeTruthy();
  });

  it.each([
    ["en", en],
    ["fr", fr],
    ["ar", ar],
  ] as const)("marks a skill only the candidate describes, from search to comparison (%s)", async (language, text) => {
    const { backend, orgId } = setUp(language);
    const label = text.recruiting.self_described;
    const described = { ...ANA, skills: ANA.skills.map((s) => ({ ...s, ...DESCRIBED })) };
    backend.recruiting.setCandidates([described]);
    visit(`/organizations/${orgId}/candidates?skill=python`);
    const badge = await screen.findByText(label);
    expect(badge.className).toBe("badge badge-self_described");
    const filter = screen.getByLabelText(text.recruiting.min_status);
    const hint = document.getElementById(filter.getAttribute("aria-describedby") ?? "");
    expect(hint?.textContent).toBe(text.recruiting.min_status_hint);

    visit(`/organizations/${orgId}/candidates/${ANA.code}`);
    expect((await screen.findByText(label)).className).toBe("badge badge-self_described");
    expect(screen.queryByText(text.skills.status.demonstrated)).toBeNull();

    const [first] = COMPARISON.candidates;
    if (!first) throw new Error("nobody to compare");
    backend.recruiting.setComparison({
      ...COMPARISON,
      candidates: [{ ...first, matched: [{ ...PYTHON, ...DESCRIBED }, { ...SQL, ...CODED }] }],
    });
    visit(`/organizations/${orgId}/compare?posting=p1&codes=${BOB.code}`);
    const python = text.recruiting.skill_self_described.replace("{{skill}}", PYTHON.names[language]);
    const matched = await screen.findByText(python, { exact: false });
    expect(matched.textContent).toContain(SQL.names[language]);
    expect(matched.textContent?.split(label)).toHaveLength(2); // Python only, not SQL
  });

  it("shows the status when the candidate hasn't agreed to share who describes it", async () => {
    const { backend, orgId } = setUp();
    const older = ANA.skills.map((s) => ({ ...s, self_described: null }));
    backend.recruiting.setCandidates([{ ...ANA, skills: older }]);
    visit(`/organizations/${orgId}/candidates/${ANA.code}`);
    expect(await screen.findByText(en.skills.status.demonstrated)).toBeTruthy();
    expect(screen.queryByText(R.self_described)).toBeNull();
  });

  it("works in Arabic", async () => {
    const { orgId } = setUp("ar");
    visit(`/organizations/${orgId}/candidates`);
    expect(await screen.findByRole("heading", { name: ar.recruiting.search_title })).toBeTruthy();
    await searchFor("بايثون", ar.recruiting);
    expect(await screen.findByRole("heading", { name: `المرشح ${ANA.code}` })).toBeTruthy();
    expect(document.documentElement.dir).toBe("rtl");
  });
});
