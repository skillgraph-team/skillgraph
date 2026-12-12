/**
 * Notification screens (M13.11) with the pretend backend: the menu's unread count, the
 * list with "New" marks, mark all as read (the count clears), preferences saved at once,
 * and the digest's unsubscribe link working without a login; Arabic too.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import type { NotificationItem } from "../api/notifications";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const N = en.notifications;
const EMAIL = "me@example.com";

afterEach(() => {
  vi.unstubAllGlobals();
});

const ITEMS: NotificationItem[] = [
  { id: "n1", kind: "new_match", opportunity_id: "p1", title: "Python intern", organization: "Acme",
    category: "strong", read: false, created_at: "2026-12-12T09:00:00Z" },
  { id: "n2", kind: "new_match", opportunity_id: "p2", title: "Data intern", organization: "Beta",
    category: "strong", read: true, created_at: "2026-12-10T09:00:00Z" },
];

function open(path: string, language: "en" | "ar" = "en") {
  const backend = fakeBackend();
  backend.addUser(EMAIL, "a long enough password", language);
  backend.logIn(EMAIL);
  backend.setNotifications(EMAIL, ITEMS);
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
  return backend;
}

describe("notifications", () => {
  it("counts unread ones in the menu, lists them and marks them read", async () => {
    open("/notifications");
    const menu = await screen.findByRole("navigation", { name: en.nav.label });
    expect(await within(menu).findByRole("link", { name: "Notifications, 1 unread" })).toBeTruthy();
    expect(await screen.findByText("Python intern")).toBeTruthy();
    expect(screen.getAllByText(N.new)).toHaveLength(1);
    expect(screen.getAllByRole("link", { name: N.see })[0]?.getAttribute("href")).toBe(
      "/opportunities/search?q=Python%20intern",
    );
    fireEvent.click(screen.getByRole("button", { name: N.mark_all }));
    await vi.waitFor(() => expect(screen.queryAllByText(N.new)).toHaveLength(0));
  });

  it("saves the preferences as soon as they change", async () => {
    const backend = open("/notifications");
    const digest = await screen.findByRole("checkbox", { name: N.weekly_digest });
    fireEvent.click(digest);
    expect(await screen.findByText(N.saved)).toBeTruthy();
    expect(backend.calls).toContain("PUT /notifications/preferences");
  });

  it("unsubscribes from the digest without a login", async () => {
    fakeBackend();
    render(
      <MemoryRouter initialEntries={["/unsubscribe?token=good"]}>
        <App />
      </MemoryRouter>,
    );
    expect(await screen.findByText(N.unsubscribed)).toBeTruthy();
  });

  it("works in Arabic", async () => {
    open("/notifications", "ar");
    expect(await screen.findByRole("heading", { name: ar.notifications.title })).toBeTruthy();
    expect(await screen.findByText(ar.notifications.mark_all)).toBeTruthy();
  });
});
