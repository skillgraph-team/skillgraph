import { describe, expect, it } from "vitest";

import { safeHttpUrl } from "./safeUrl";

describe("safeHttpUrl", () => {
  it("keeps http and https addresses", () => {
    expect(safeHttpUrl("https://example.com/a?b=1")).toBe("https://example.com/a?b=1");
    expect(safeHttpUrl("http://example.com")).toBe("http://example.com");
  });

  it("drops anything that could run when clicked, or isn't an address", () => {
    for (const bad of ["javascript:alert(1)", "data:text/html,<b>", "vbscript:x", "not a url", "", null]) {
      expect(safeHttpUrl(bad)).toBeUndefined();
    }
  });
});
