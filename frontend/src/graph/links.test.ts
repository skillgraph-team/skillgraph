import { describe, expect, it } from "vitest";

import { connected } from "./links";

const LINKS = [
  { from: "cv", to: "postgresql" },
  { from: "repo", to: "postgresql" },
  { from: "repo", to: "python" },
  { from: "postgresql", to: "sql" },
  { from: "sql", to: "databases" },
];

describe("connected", () => {
  it("follows the links both ways, but not back down another branch", () => {
    expect([...connected(LINKS, "postgresql")].sort()).toEqual([
      "cv", "databases", "postgresql", "repo", "sql",
    ]); // python shares a source with it, but isn't connected to it
    expect([...connected(LINKS, "repo")].sort()).toEqual([
      "databases", "postgresql", "python", "repo", "sql",
    ]);
  });

  it("ends when the links loop", () => {
    const loop = [{ from: "a", to: "b" }, { from: "b", to: "a" }];
    expect([...connected(loop, "a")].sort()).toEqual(["a", "b"]);
  });
});
