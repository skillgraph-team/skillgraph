/**
 * Student privacy screens (M14.7) with the pretend backend: the visibility setting (consent
 * before sharing, a changed text, "off" cancels requests), who viewed the profile (employer, counts, last
 * time), and the contact requests inbox (accept with consent and optional GitHub, decline,
 * stop sharing, an already-answered request); French and Arabic too.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { ContactRequest, ProfileViews, SharingSetting } from "../api/privacy";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import fr from "../locales/fr.json";
import { fakeBackend } from "../test/fakeBackend";

const S = en.sharing;
const C = en.contact_requests;
const EMAIL = "me@example.com";

afterEach(() => {
  vi.unstubAllGlobals();
});

const VIEWS: ProfileViews[] = [
  { organization: "Acme", listed: 3, viewed: 2, last_at: "2026-12-10T09:00:00Z" },
];

const PENDING: ContactRequest = {
  id: "r1", organization: "Acme", message: "We'd like to talk about our backend internship.",
  posting: "Backend intern", status: "pending", share_github: false,
  created_at: "2026-12-10T09:00:00Z", expires_at: "2027-01-09T09:00:00Z",
};
const ACCEPTED: ContactRequest = { ...PENDING, id: "r2", organization: "Beta", posting: null,
  status: "accepted" };

function open(
  path: string,
  setUp: { views?: ProfileViews[]; requests?: ContactRequest[]; sharing?: SharingSetting } = {},
  language: "en" | "fr" | "ar" = "en",
) {
  const backend = fakeBackend();
  const user = backend.addUser(EMAIL, "a long enough password", language);
  backend.logIn(EMAIL);
  backend.privacy.setViews(user, setUp.views ?? []);
  if (setUp.sharing) backend.privacy.setSharingOf(user, setUp.sharing);
  backend.privacy.setRequests(user, structuredClone(setUp.requests ?? []));
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  return { backend, user };
}

describe("the privacy page", () => {
  it("is in the menu, starts off, and needs consent before sharing", async () => {
    const { backend, user } = open("/privacy");
    const menu = await screen.findByRole("navigation", { name: en.nav.label });
    expect(within(menu).getByRole("link", { name: en.nav.privacy }).getAttribute("href")).toBe(
      "/privacy",
    );
    const off = await screen.findByRole("radio", { name: S.level.hidden });
    await vi.waitFor(() => expect((off as HTMLInputElement).checked).toBe(true));
    expect(screen.getByText(S.off_effect)).toBeTruthy();

    fireEvent.click(screen.getByRole("radio", { name: S.level.skills }));
    const save = screen.getByRole("button", { name: S.save });
    expect((save as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox", { name: S.consent }));
    fireEvent.click(save);

    expect(await screen.findByText(S.saved)).toBeTruthy();
    expect(backend.bodies.at(-1)).toEqual({ level: "skills", consent: true });
    expect(backend.privacy.sharingOf(user).level).toBe("skills");
    expect(screen.getByText(/You agreed on/)).toBeTruthy();
  });

  it("turning sharing off cancels pending requests and hides accepted contacts", async () => {
    const { backend, user } = open("/privacy", { requests: [PENDING, ACCEPTED] });
    fireEvent.click(await screen.findByRole("radio", { name: S.level.skills_with_evidence }));
    fireEvent.click(screen.getByRole("checkbox", { name: S.consent }));
    fireEvent.click(screen.getByRole("button", { name: S.save }));
    await screen.findByText(S.saved);

    fireEvent.click(screen.getByRole("radio", { name: S.level.hidden }));
    fireEvent.click(screen.getByRole("button", { name: S.save }));
    await vi.waitFor(() => expect(backend.privacy.sharingOf(user).level).toBe("hidden"));
    expect(backend.privacy.requestsOf(user).map((r) => r.status)).toEqual([
      "cancelled",
      "withdrawn",
    ]);
  });

  it.each([
    ["en", en],
    ["fr", fr],
    ["ar", ar],
  ] as const)("says the text changed and lets them agree again (%s)", async (language, text) => {
    const older = {
      level: "skills_with_evidence", consented_at: "2026-12-01T09:00:00Z", text_changed: true,
    } as const;
    const { backend, user } = open("/privacy", { sharing: older }, language);
    const plain = (s: string) => s.replace(/\s+/g, " "); // French has narrow spaces
    const news = plain(text.sharing.text_changed);
    expect(await screen.findByText(news)).toBeTruthy();
    // Nothing changes until they agree: the level is kept, and Save waits for the box.
    const kept = screen.getAllByRole<HTMLInputElement>("radio").filter((r) => r.checked);
    expect(kept.map((r) => r.value)).toEqual(["skills_with_evidence"]);
    const save = screen.getByRole("button", { name: text.sharing.save });
    expect((save as HTMLButtonElement).disabled).toBe(true);
    expect(backend.privacy.sharingOf(user)).toEqual(older);

    fireEvent.click(screen.getByRole("checkbox", { name: plain(text.sharing.consent) }));
    fireEvent.click(save);
    expect(await screen.findByText(plain(text.sharing.saved))).toBeTruthy();
    expect(backend.bodies.at(-1)).toEqual({ level: "skills_with_evidence", consent: true });
    expect(screen.queryByText(news)).toBeNull();
  });

  it("says nothing about a changed text to someone who agreed to the present one", async () => {
    open("/privacy", {
      sharing: { level: "skills", consented_at: "2026-12-25T09:00:00Z", text_changed: false },
    });
    expect(await screen.findByText(/You agreed on/)).toBeTruthy();
    expect(screen.queryByText(S.text_changed)).toBeNull();
  });

  it("lists who viewed the profile, with counts and the last time", async () => {
    open("/privacy", { views: VIEWS });
    const table = await screen.findByRole("table");
    const [, row] = within(table).getAllByRole("row");
    expect(row?.textContent).toBe("Acme23December 10, 2026");
    expect(screen.getByRole("columnheader", { name: S.views_viewed })).toBeTruthy();
  });

  it("says when nobody has viewed it yet, and links to the requests", async () => {
    open("/privacy");
    expect(await screen.findByText(S.views_none)).toBeTruthy();
    expect(screen.getByRole("link", { name: S.see_requests }).getAttribute("href")).toBe(
      "/contact-requests",
    );
  });
});

describe("the contact requests inbox", () => {
  it("accepts only after the consent box, sharing GitHub only if ticked", async () => {
    const { backend } = open("/contact-requests", { requests: [PENDING] });
    expect(await screen.findByText(PENDING.message)).toBeTruthy();
    expect(screen.getByText("About: Backend intern")).toBeTruthy();
    expect(screen.getByText(C.status.pending)).toBeTruthy();

    const accept = screen.getByRole("button", { name: C.accept });
    expect((accept as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox", { name: en.sharing.contact_consent }));
    fireEvent.click(screen.getByRole("checkbox", { name: C.share_github }));
    fireEvent.click(accept);

    expect(await screen.findByText(C.status.accepted_github)).toBeTruthy();
    expect(screen.getByText(C.answered)).toBeTruthy();
    expect(backend.calls).toContain("POST /profile/contact-requests/r1/accept");
    expect(backend.bodies).toContainEqual({ share_github: true });
  });

  it("declines, and stops sharing an accepted contact", async () => {
    open("/contact-requests", { requests: [PENDING, ACCEPTED] });
    fireEvent.click(await screen.findByRole("button", { name: C.decline }));
    expect(await screen.findByText(C.status.declined)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: C.withdraw }));
    expect(await screen.findByText(C.status.withdrawn)).toBeTruthy();
    expect(screen.queryByRole("button", { name: C.withdraw })).toBeNull();
  });

  it("explains a request that was already answered", async () => {
    const { backend } = open("/contact-requests", { requests: [PENDING] });
    const decline = await screen.findByRole("button", { name: C.decline });
    // Answered in another tab meanwhile: the backend refuses with its generic code.
    backend.answerNextWith(409, { detail: { code: "not_pending" } });
    fireEvent.click(decline);
    expect((await screen.findByRole("alert")).textContent).toBe(C.not_pending);
  });

  it("is empty at first", async () => {
    open("/contact-requests");
    expect(await screen.findByText(C.none)).toBeTruthy();
  });
});

describe("in other languages", () => {
  it("shows the inbox in French", async () => {
    open("/contact-requests", { requests: [PENDING] }, "fr");
    expect(await screen.findByRole("heading", { name: fr.contact_requests.title })).toBeTruthy();
    expect(screen.getByText(fr.contact_requests.status.pending)).toBeTruthy();
  });

  it("shows the privacy page in Arabic", async () => {
    open("/privacy", { views: VIEWS }, "ar");
    expect(await screen.findByRole("heading", { name: ar.nav.privacy, level: 1 })).toBeTruthy();
    expect(await screen.findByRole("radio", { name: ar.sharing.level.hidden })).toBeTruthy();
    expect(await screen.findByRole("columnheader", { name: ar.sharing.views_employer })).toBeTruthy();
  });
});
