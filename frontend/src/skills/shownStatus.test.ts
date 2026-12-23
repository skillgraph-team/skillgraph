/** Tests for the label a skill gets on the student's screens (D-050). */
import { describe, expect, it } from "vitest";

import { shownStatus } from "./shownStatus";

describe("shownStatus", () => {
  it("says described on the CV only for a demonstrated skill nothing else supports", () => {
    expect(shownStatus({ status: "demonstrated", supported_by_cv_only: true })).toBe(
      "described_on_cv",
    );
    expect(shownStatus({ status: "demonstrated", supported_by_cv_only: false })).toBe(
      "demonstrated",
    );
  });

  it.each(["assessed", "claimed", "unverified"] as const)("never changes %s", (status) => {
    for (const supported_by_cv_only of [true, false])
      expect(shownStatus({ status, supported_by_cv_only })).toBe(status);
  });
});
