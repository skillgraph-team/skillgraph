/**
 * The M12 sources and history screens (M12.8) with the pretend backend: a certificate is
 * uploaded and its link checked (checked, or a name/title mismatch), a portfolio needs
 * consent first and then imports, the weekly update switch saves, and profile updates show
 * on the dashboard and on their own page; in French and Arabic too.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { ProfileChange } from "../api/history";
import { i18n } from "../i18n";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import fr from "../locales/fr.json";
import { fakeBackend } from "../test/fakeBackend";

const S = en.sources;
const H = en.history;
const EMAIL = "me@example.com";

afterEach(async () => {
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

function open(path: string, language: "en" | "fr" | "ar" = "en") {
  const backend = fakeBackend();
  const user = backend.addUser(EMAIL, "a long enough password", language);
  backend.logIn(EMAIL);
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  return { backend, user };
}

const region = (name: string) => within(screen.getByRole("region", { name }));

function change(id: string, over: Partial<ProfileChange> = {}): ProfileChange {
  return {
    id,
    build_id: "b1",
    skill_id: "python",
    names: { en: "Python", fr: "Python", ar: "بايثون" },
    change: "added",
    cause: "new_source",
    status_before: null,
    confidence_before: null,
    status_after: "claimed",
    confidence_after: "high",
    status_move: null,
    confidence_move: null,
    evidence: [],
    created_at: "2026-12-13T10:00:00Z",
    ...over,
  };
}

async function uploadCertificate() {
  await screen.findByRole("heading", { name: S.certificate.title });
  const file = new File(["%PDF-1.7"], "cert.pdf", { type: "application/pdf" });
  const section = region(S.certificate.title);
  fireEvent.change(section.getByLabelText(S.certificate.file), {
    target: { files: [file] },
  });
  fireEvent.click(section.getByRole("button", { name: S.certificate.upload }));
}

describe("certificates", () => {
  it("uploads one, checks its link and shows it in the list", async () => {
    const { backend } = open("/sources");
    await uploadCertificate();
    const added = await region(S.certificate.title).findByText(/Added:/);
    expect(added.textContent).toContain(S.link_status.checked);
    expect(backend.calls.some((c) => c.endsWith("/certificate-check"))).toBe(
      true,
    );
    const list = region(S.list.title);
    expect(await list.findByText(/Link checked/)).toBeTruthy();
  });

  it("says when the issuer's page shows another name or title", async () => {
    const { backend } = open("/sources");
    backend.newSources.state.linkResult = "mismatch";
    await uploadCertificate();
    const added = await region(S.certificate.title).findByText(/Added:/);
    expect(added.textContent).toContain(S.link_status.mismatch);
  });
});

describe("portfolio", () => {
  it("asks for consent, then imports and lists the site with its address", async () => {
    open("/sources");
    await screen.findByRole("heading", { name: S.portfolio.title });
    const section = region(S.portfolio.title);
    expect(await section.findByText(S.portfolio.consent.what)).toBeTruthy();
    fireEvent.click(
      section.getByRole("button", { name: S.portfolio.consent.allow }),
    );

    const field = await section.findByLabelText(S.portfolio.url);
    fireEvent.change(field, { target: { value: "sam.example" } });
    fireEvent.click(section.getByRole("button", { name: S.portfolio.import }));
    expect((await section.findByRole("alert")).textContent).toBe(
      S.portfolio.url_invalid,
    );

    fireEvent.change(field, { target: { value: "https://sam.example/" } });
    fireEvent.click(section.getByRole("button", { name: S.portfolio.import }));
    expect(await section.findByText(S.portfolio.imported)).toBeTruthy();
    const link = await region(S.list.title).findByRole("link", {
      name: "Sam's portfolio",
    });
    expect(link.getAttribute("href")).toBe("https://sam.example/");
  });

  it("explains a refused address and withdraws with a confirmation", async () => {
    open("/sources");
    await screen.findByRole("heading", { name: S.portfolio.title });
    const section = region(S.portfolio.title);
    fireEvent.click(
      await section.findByRole("button", { name: S.portfolio.consent.allow }),
    );
    fireEvent.change(await section.findByLabelText(S.portfolio.url), {
      target: { value: "http://localhost/" },
    });
    fireEvent.click(section.getByRole("button", { name: S.portfolio.import }));
    expect((await section.findByRole("alert")).textContent).toBe(
      en.errors.portfolio_address_refused,
    );

    fireEvent.click(
      section.getByRole("button", { name: S.portfolio.withdraw }),
    );
    fireEvent.click(
      section.getByRole("button", { name: en.profile.delete_yes }),
    );
    expect(
      await section.findByRole("button", { name: S.portfolio.consent.allow }),
    ).toBeTruthy();
  });
});

describe("weekly update and LinkedIn", () => {
  it("saves the switch at once and explains the LinkedIn export", async () => {
    const { backend } = open("/sources");
    await screen.findByRole("heading", { name: S.resync.title });
    expect(screen.getByText(S.cv.linkedin_hint)).toBeTruthy();
    const box = await region(S.resync.title).findByRole("checkbox", {
      name: S.resync.label,
    });
    expect((box as HTMLInputElement).checked).toBe(true);
    fireEvent.click(box);
    expect(
      await region(S.resync.title).findByText(S.resync.saved),
    ).toBeTruthy();
    expect(backend.calls).toContain("PUT /profile/resync");
  });
});

describe("profile updates", () => {
  it("shows the latest on the dashboard, with a link to all of them", async () => {
    const backend = fakeBackend();
    const user = backend.addUser(EMAIL, "a long enough password");
    backend.logIn(EMAIL);
    backend.newSources.setHistory(user, [
      change("c1"),
      change("c2", {
        skill_id: "sql",
        names: { en: "SQL", fr: "SQL", ar: "SQL" },
        change: "changed",
        cause: "resync",
        status_before: "claimed",
        confidence_before: "low",
        status_after: "demonstrated",
        confidence_after: "medium",
        status_move: "up",
      }),
    ]);
    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );
    const section = within(
      await screen.findByRole("region", { name: H.recent }),
    );
    expect(await section.findByText("Python")).toBeTruthy();
    expect(section.getByText("added (claimed, high confidence)")).toBeTruthy();
    expect(
      section.getByText(
        /went up: claimed, low confidence → demonstrated, medium confidence/,
      ),
    ).toBeTruthy();
    expect(section.getByText(/Weekly update/)).toBeTruthy();
    expect(section.getByText(H.status_note)).toBeTruthy(); // D-050
    expect(
      section.getByRole("link", { name: H.all }).getAttribute("href"),
    ).toBe("/history");
  });

  it("pages through the full history", async () => {
    const backend = fakeBackend();
    const user = backend.addUser(EMAIL, "a long enough password");
    backend.logIn(EMAIL);
    backend.newSources.setHistory(
      user,
      Array.from({ length: 25 }, (_, n) =>
        change(`c${n}`, { cause: n === 24 ? "correction" : "rebuild" }),
      ),
    );
    render(
      <MemoryRouter initialEntries={["/history"]}>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByText("Page 1 of 2")).toBeTruthy();
    expect(screen.getAllByText("Python")).toHaveLength(20);
    fireEvent.click(screen.getByRole("button", { name: H.next }));
    expect(await screen.findByText("Page 2 of 2")).toBeTruthy();
    expect(screen.getAllByText("Python")).toHaveLength(5);
    expect(screen.getByText(/Source removed/)).toBeTruthy();
  });

  it("works in French and in Arabic", async () => {
    await i18n.changeLanguage("fr");
    open("/sources", "fr");
    expect(
      await screen.findByRole("heading", {
        name: fr.sources.certificate.title,
      }),
    ).toBeTruthy();
    expect(
      screen.getByRole("heading", { name: fr.sources.portfolio.title }),
    ).toBeTruthy();
  });

  it("shows the history page right to left in Arabic", async () => {
    await i18n.changeLanguage("ar");
    const { backend, user } = open("/history", "ar");
    backend.newSources.setHistory(user, []);
    expect(
      await screen.findByRole("heading", { level: 1, name: ar.history.title }),
    ).toBeTruthy();
    expect(await screen.findByText(ar.history.empty)).toBeTruthy();
    expect(document.documentElement.dir).toBe("rtl");
  });
});
