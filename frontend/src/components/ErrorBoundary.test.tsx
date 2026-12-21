/** The error boundary (audit fix): a screen that crashes shows a message, not a blank page. */
import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import en from "../locales/en.json";
import "../i18n";
import { ErrorBoundary } from "./ErrorBoundary";

function Broken(): never {
  throw new Error("a bug while drawing");
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ErrorBoundary", () => {
  it("shows the generic error and a reload button, then recovers on another page", () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const { rerender } = render(
      <ErrorBoundary resetKey="/skills">
        <Broken />
      </ErrorBoundary>,
    );
    expect(screen.getByRole("alert").textContent).toContain(en.errors.unknown);
    expect(screen.getByRole("button", { name: en.errors.reload })).toBeTruthy();

    rerender(
      <ErrorBoundary resetKey="/sources">
        <p>Sources</p>
      </ErrorBoundary>,
    );
    expect(screen.getByText("Sources")).toBeTruthy();
  });
});
