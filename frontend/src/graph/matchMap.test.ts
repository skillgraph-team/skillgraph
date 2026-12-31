import { describe, expect, it } from "vitest";

import type { MatchedSkill } from "../api/matches";
import type { SourceSummary } from "../api/sources";
import { buildMatchMap, layoutMatchMap, POSTING } from "./matchMap";

function skill(id: string, fields: Partial<MatchedSkill> = {}): MatchedSkill {
  return {
    skill_id: id,
    names: { en: id, fr: id, ar: id },
    importance: "required",
    group: "matched",
    raw_text: id,
    via: null,
    via_names: null,
    alternative_id: null,
    evidence: null,
    ...fields,
  };
}

const from = (sourceId: string | null) => ({
  id: `e-${sourceId}`,
  source_id: sourceId,
  type: "cv_project",
  quote: "…",
  language: "en" as const,
});

const source = (id: string): SourceSummary => ({
  id, kind: "cv", title: id, language: "en", url: null, created_at: "2026-12-01",
});

const SKILLS = [
  skill("docker", { group: "missing", importance: "nice_to_have" }),
  skill("git", { group: "missing" }),
  skill("python", { evidence: from("cv") }),
  skill("sql", { evidence: from("cv"), group: "to_strengthen" }),
  skill("typed", { evidence: from(null) }),
  skill("old", { evidence: from("deleted") }),
];

describe("buildMatchMap", () => {
  const map = buildMatchMap(SKILLS, [source("cv"), source("unused")]);

  it("has the posting, every asked skill once and only the cited sources", () => {
    expect(map.items.map((i) => i.id)).toEqual([
      POSTING,
      "skill:python", "skill:typed", "skill:old", "skill:sql", "skill:git", "skill:docker",
      "source:cv",
    ]); // matched, to strengthen, missing; required first
  });

  it("links evidence to skills and skills to the posting; a missing skill's link is a gap", () => {
    expect(map.links).toContainEqual({ from: "source:cv", to: "skill:python", gap: false });
    expect(map.links).toContainEqual({ from: "skill:python", to: POSTING, gap: false });
    expect(map.links).toContainEqual({ from: "skill:git", to: POSTING, gap: true });
    expect(map.links.filter((l) => l.to === "skill:git")).toEqual([]);
    expect(map.links).toHaveLength(6 + 2);
  });
});

describe("layoutMatchMap", () => {
  it("goes from the sources to the posting, mirrored right to left", () => {
    const map = buildMatchMap(SKILLS, [source("cv")]);
    for (const [direction, sign] of [["ltr", 1], ["rtl", -1]] as const) {
      const placed = layoutMatchMap(map, direction);
      const x = (id: string) => (placed.get(id)?.x ?? NaN) * sign;
      expect(x("source:cv")).toBeLessThan(x("skill:python"));
      expect(x("skill:python")).toBeLessThan(x(POSTING));
      expect(x("skill:git")).toBe(x("skill:python")); // the skills are one column
    }
  });
});
