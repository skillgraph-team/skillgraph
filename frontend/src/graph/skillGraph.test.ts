import { describe, expect, it } from "vitest";

import type { Evidence, Skill, SkillRelations } from "../api/skills";
import type { SourceSummary } from "../api/sources";
import {
  buildSkillGraph,
  groupsAbove,
  layoutGraph,
  SKILL_SIZE,
  skillsBelow,
  sourcesOf,
} from "./skillGraph";

function evidence(sourceId: string | null): Evidence {
  return {
    id: `e-${sourceId}`,
    source_id: sourceId,
    type: "cv_skills_list",
    quote: "PostgreSQL",
    location: {},
    language: "en",
    judgement: "supports",
    reason_code: "named_in_list",
    explanation: null,
  };
}

function skill(id: string, fields: Partial<Skill> = {}): Skill {
  return {
    id: `us-${id}`,
    skill_id: id,
    names: { en: id, fr: id, ar: id },
    category: "tool",
    status: "claimed",
    confidence: "medium",
    reason: { code: "named_in_list", evidence_id: null },
    hidden: false,
    disputed: false,
    note: null,
    produced_by: "rules",
    agent_run_id: null,
    agent_language: null,
    code_check: null,
    supported_by_cv_only: false,
    repos: "none",
    evidence: [evidence("cv")],
    ...fields,
  };
}

function source(id: string, kind: SourceSummary["kind"] = "cv"): SourceSummary {
  return { id, kind, title: id, language: "en", url: null, created_at: "2026-12-01" };
}

const names = (id: string) => ({ en: id, fr: id, ar: id });
const RELATIONS: SkillRelations = {
  groups: [
    { skill_id: "sql", names: names("sql") },
    { skill_id: "databases", names: names("databases") },
  ],
  relations: [
    { child_id: "postgresql", parent_id: "sql" },
    { child_id: "sql", parent_id: "databases" },
  ],
};

describe("buildSkillGraph", () => {
  const graph = buildSkillGraph(
    [
      skill("postgresql", { evidence: [evidence("cv"), evidence("repo")] }),
      skill("python", { evidence: [evidence("repo"), evidence(null)] }),
      skill("hidden-one", { hidden: true }),
    ],
    RELATIONS,
    [source("cv"), source("repo", "github_repo"), source("unused")],
  );
  const ids = graph.items.map((i) => i.id);

  it("has the shown skills, their groups and the cited sources", () => {
    expect(ids).toEqual([
      "skill:postgresql",
      "skill:python",
      "group:sql",
      "group:databases",
      "source:cv",
      "source:repo",
    ]);
  });

  it("links sources to skills and skills to their groups", () => {
    expect(graph.links).toEqual(
      expect.arrayContaining([
        { from: "skill:postgresql", to: "group:sql" },
        { from: "group:sql", to: "group:databases" },
        { from: "source:repo", to: "skill:python" },
      ]),
    );
    expect(graph.links).toHaveLength(5);
  });

  it("answers the panel's questions", () => {
    expect(groupsAbove(graph, "skill:postgresql").map((i) => i.id)).toEqual([
      "group:sql",
      "group:databases",
    ]);
    expect(skillsBelow(graph, "group:databases").map((s) => s.skill_id)).toEqual([
      "postgresql",
    ]);
    expect(skillsBelow(graph, "source:repo").map((s) => s.skill_id)).toEqual([
      "postgresql",
      "python",
    ]);
    expect(sourcesOf(graph, "skill:postgresql").map((s) => s.id)).toEqual(["cv", "repo"]);
  });

  it("uses a skill the user has as the group, rather than a second node", () => {
    const own = buildSkillGraph([skill("postgresql"), skill("sql")], RELATIONS, []);
    expect(own.items.map((i) => i.id)).toEqual([
      "skill:postgresql",
      "skill:sql",
      "group:databases",
    ]);
    expect(own.links).toContainEqual({ from: "skill:postgresql", to: "skill:sql" });
  });
});

describe("layoutGraph", () => {
  const graph = buildSkillGraph([skill("postgresql")], RELATIONS, [source("cv")]);

  it("puts sources, skills and groups in columns, mirrored right to left", () => {
    const ltr = layoutGraph(graph, "ltr");
    const x = (id: string) => ltr.get(id)?.x ?? NaN;
    expect(x("source:cv")).toBeLessThan(x("skill:postgresql"));
    expect(x("skill:postgresql")).toBeLessThan(x("group:sql"));

    const rtl = layoutGraph(graph, "rtl");
    const rx = (id: string) => rtl.get(id)?.x ?? NaN;
    expect(rx("source:cv")).toBeGreaterThan(rx("skill:postgresql"));
    expect(rx("skill:postgresql")).toBeGreaterThan(rx("group:sql"));
  });

  it("sizes skills by confidence", () => {
    const sized = buildSkillGraph(
      [skill("a", { confidence: "low" }), skill("b", { confidence: "high" })],
      { groups: [], relations: [] },
      [],
    );
    const placed = layoutGraph(sized, "ltr");
    expect(placed.get("skill:a")?.width).toBe(SKILL_SIZE.low.width);
    expect(placed.get("skill:b")?.width).toBe(SKILL_SIZE.high.width);
  });

  it("lays out a large profile without overlaps", () => {
    const many = Array.from({ length: 150 }, (_, n) =>
      skill(`s${n}`, { evidence: [evidence(`src${n % 12}`)] }),
    );
    const large = buildSkillGraph(
      many,
      {
        groups: [{ skill_id: "g", names: names("g") }],
        relations: many.slice(0, 50).map((s) => ({ child_id: s.skill_id, parent_id: "g" })),
      },
      Array.from({ length: 12 }, (_, n) => source(`src${n}`)),
    );
    const placed = [...layoutGraph(large, "ltr").entries()];
    expect(placed).toHaveLength(150 + 1 + 12);
    const overlaps: string[] = [];
    for (const [i, [idA, a]] of placed.entries())
      for (const [idB, b] of placed.slice(i + 1))
        if (a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height)
          overlaps.push(`${idA} ${JSON.stringify(a)} / ${idB} ${JSON.stringify(b)}`);
    expect(overlaps).toEqual([]);
  });
});
