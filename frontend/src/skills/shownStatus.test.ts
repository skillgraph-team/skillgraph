/** Tests for the label a skill gets (D-050, D-051). */
import { describe, expect, it } from "vitest";

import { shownStatus } from "./shownStatus";

describe("shownStatus", () => {
  it("says self-described only for a demonstrated skill nothing else supports", () => {
    expect(shownStatus({ status: "demonstrated", self_described: true })).toBe(
      "self_described",
    );
    expect(shownStatus({ status: "demonstrated", self_described: false })).toBe(
      "demonstrated",
    );
  });

  it("keeps the status when a candidate hasn't agreed to share it", () => {
    expect(shownStatus({ status: "demonstrated", self_described: null })).toBe("demonstrated");
  });

  it.each(["assessed", "claimed", "unverified"] as const)("never changes %s", (status) => {
    for (const self_described of [true, false, null])
      expect(shownStatus({ status, self_described })).toBe(status);
  });
});
