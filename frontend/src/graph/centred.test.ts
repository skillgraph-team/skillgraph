import { describe, expect, it } from "vitest";

import type { Skill } from "../api/skills";
import type { SourceSummary } from "../api/sources";
import type { Placed } from "./columns";
import { buildCentred, layoutCentred, YOU } from "./centred";
import type { GraphItem, SkillGraph } from "./skillGraph";

function skill(id: string, status: Skill["status"], selfDescribed = false): GraphItem {
  const names = { en: id, fr: id, ar: id };
  return {
    id: `skill:${id}`,
    kind: "skill",
    skill: { skill_id: id, names, status, self_described: selfDescribed } as Skill,
  };
}

const source = (id: string): GraphItem => ({
  id: `source:${id}`,
  kind: "source",
  source: { id, kind: "cv", title: id } as SourceSummary,
});

const GRAPH: SkillGraph = {
  items: [
    skill("java", "unverified"),
    skill("python", "demonstrated"),
    skill("sql", "assessed"),
    skill("git", "claimed"),
    skill("css", "demonstrated", true),
    { id: "group:databases", kind: "group", group: { skill_id: "databases", names: { en: "", fr: "", ar: "" } } },
    source("cv"),
  ],
  links: [
    { from: "source:cv", to: "skill:python" },
    { from: "skill:sql", to: "group:databases" },
  ],
};

const distance = (p?: Placed) =>
  p ? Math.hypot(p.x + p.width / 2, p.y + p.height / 2) : NaN;

function overlaps(placed: Map<string, Placed>): string[] {
  const all = [...placed.entries()];
  return all.flatMap(([idA, a], i) =>
    all.slice(i + 1)
      .filter(([, b]) =>
        a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height)
      .map(([idB]) => `${idA} / ${idB}`),
  );
}

describe("buildCentred", () => {
  it("links every skill to the student and its sources, without the groups", () => {
    const centred = buildCentred(GRAPH);
    expect(centred.items.map((i) => i.id)).not.toContain("group:databases");
    expect(centred.links).toContainEqual({ from: "source:cv", to: "skill:python" });
    expect(centred.links).toContainEqual({ from: "skill:java", to: YOU });
    expect(centred.links).toHaveLength(1 + 5);
  });
});

describe("layoutCentred", () => {
  it("puts the best supported skills closest, and the sources outside", () => {
    const placed = layoutCentred(buildCentred(GRAPH));
    const d = (id: string) => distance(placed.get(id));
    expect(d(YOU)).toBeCloseTo(0);
    expect(d("skill:sql")).toBeCloseTo(d("skill:python"));
    expect(d("skill:python")).toBeLessThan(d("skill:git"));
    // Demonstrated only in the student's own words (D-050): with the claimed ones.
    expect(d("skill:css")).toBeCloseTo(d("skill:git"));
    expect(d("skill:git")).toBeLessThan(d("skill:java"));
    expect(d("skill:java")).toBeLessThan(d("source:cv"));
  });

  it("never overlaps, for 1 skill and for 80", () => {
    const statuses = ["assessed", "demonstrated", "claimed", "unverified"] as const;
    for (const count of [1, 2, 7, 80]) {
      const items = Array.from({ length: count }, (_, n) =>
        skill(`s${n}`, statuses[n % 7 === 0 ? 3 : n % 3] ?? "claimed"));
      const placed = layoutCentred(buildCentred({
        items: [...items, ...Array.from({ length: 12 }, (_, n) => source(`r${n}`))],
        links: [],
      }));
      expect(placed.size).toBe(count + 12 + 1);
      expect(overlaps(placed)).toEqual([]);
    }
  });
});
