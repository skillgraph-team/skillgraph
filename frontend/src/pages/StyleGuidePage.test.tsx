/** Tests for the style guide (M10.7): every shared component, in each language. */
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { i18n } from "../i18n";
import { StyleGuidePage } from "./StyleGuidePage";

describe("StyleGuidePage", () => {
  it.each(["en", "fr", "ar"] as const)("shows every component in %s", async (language) => {
    await i18n.changeLanguage(language);
    render(<StyleGuidePage />);
    const t = i18n.getFixedT(language);

    expect(screen.getByRole("heading", { level: 1, name: t("style_guide.title") })).toBeTruthy();
    // buttons: main, secondary, danger, disabled
    expect(screen.getByRole("button", { name: t("profile.save") }).className).toContain("primary");
    expect(screen.getByRole("button", { name: t("profile.cancel") })).toBeTruthy();
    expect(screen.getByRole("button", { name: t("profile.delete") }).className).toContain("danger");
    // a form field with its label, help and error
    const field = screen.getByLabelText(t("style_guide.example_field")) as HTMLInputElement;
    expect(field.getAttribute("aria-describedby")).toBeTruthy();
    expect(screen.getByText(t("style_guide.example_error")).className).toContain("form-error");
    // the four evidence statuses, and "described on your CV" (D-050), as badges, each with its own class
    for (const status of [
      "assessed",
      "demonstrated",
      "described_on_cv",
      "claimed",
      "unverified",
    ] as const) {
      const badge = screen.getByText(t(`skills.status.${status}`), { selector: ".badge" });
      expect(badge.className).toContain(`badge-${status}`);
    }
    // the match categories, alerts, an empty and a loading state
    expect(screen.getByText(t("matches.category.strong")).className).toContain("match-strong");
    const alerts = screen.getByTestId("alerts");
    expect(within(alerts).getAllByRole("status").length + within(alerts).getAllByRole("alert").length).toBe(3);
    expect(screen.getByText(t("skills.empty")).closest(".empty-state")).toBeTruthy();
    expect(screen.getByText(t("dashboard.loading")).closest(".loading")).toBeTruthy();
  });
});
