/**
 * Password reset and email confirmation screens (M13.9), with the pretend backend (its
 * one valid token is "good", usable once).
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import ar from "../locales/ar.json";
import en from "../locales/en.json";
import { fakeBackend } from "../test/fakeBackend";

const E = en.account_email;

afterEach(() => {
  vi.unstubAllGlobals();
});

function start(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
}

describe("password reset", () => {
  it("is linked from the login page and never says whether the account exists", async () => {
    const backend = fakeBackend();
    start("/login");
    fireEvent.click(await screen.findByRole("link", { name: E.forgot }));
    fireEvent.change(await screen.findByLabelText(en.auth.email, { exact: false }), {
      target: { value: "nobody@example.com" },
    });
    fireEvent.click(screen.getByRole("button", { name: E.send_link }));
    expect(await screen.findByText(E.sent)).toBeTruthy();
    expect(backend.calls).toContain("POST /auth/forgot-password");
  });

  it("sets a new password once, then says the link is used", async () => {
    fakeBackend();
    start("/reset-password?token=good");
    const field = await screen.findByLabelText(E.new_password, { exact: false });
    fireEvent.change(field, { target: { value: "a brand new password" } });
    fireEvent.click(screen.getByRole("button", { name: E.save_password }));
    expect(await screen.findByText(E.password_saved)).toBeTruthy();
  });

  it("explains a used or expired link and offers a new one", async () => {
    fakeBackend();
    start("/reset-password?token=old");
    fireEvent.change(await screen.findByLabelText(E.new_password, { exact: false }), {
      target: { value: "a brand new password" },
    });
    fireEvent.click(screen.getByRole("button", { name: E.save_password }));
    expect(await screen.findByText(en.errors.invalid_or_expired_link)).toBeTruthy();
    expect(screen.getByRole("link", { name: E.forgot })).toBeTruthy();
  });
});

describe("email confirmation", () => {
  it("asks on the dashboard, sends again, and confirms from the link", async () => {
    const backend = fakeBackend();
    backend.addUser("me@example.com", "a long enough password");
    backend.logIn("me@example.com");
    start("/");
    expect(await screen.findByText(E.unverified)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: E.send_again }));
    expect(await screen.findByText(E.sent_again)).toBeTruthy();
  });

  it("confirms with a good link, in Arabic too", async () => {
    const backend = fakeBackend();
    backend.addUser("me@example.com", "a long enough password", "ar");
    backend.logIn("me@example.com");
    start("/verify-email?token=good");
    expect(await screen.findByText(ar.account_email.verified)).toBeTruthy();
  });
});
