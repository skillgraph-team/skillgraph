/**
 * The skill graph (M16.4) as plain data: which nodes and links to draw, where to put them,
 * and the lookups the side panel and the list view need. No React here, so it's tested
 * on its own (skillGraph.test.ts).
 *
 * Nodes:
 * - `skill`: one of the user's shown (not hidden) skills, from GET /skills;
 * - `group`: a skill-list group above them that the user doesn't have themselves
 *   (GET /skills/relations: PostgreSQL → SQL → Databases);
 * - `source`: a CV, repository, project or certificate cited by a shown skill's evidence.
 * Links go source → skill (evidence) and skill or group → its parent group.
 *
 * `layoutGraph` places the nodes with dagre in columns: sources, then skills, then
 * groups, left to right, or right to left for Arabic (`rankdir` RL). Node sizes are set
 * here because dagre needs numbers: skills grow with their confidence.
 */
import dagre from "@dagrejs/dagre";

import type { Confidence, GroupNode, Skill, SkillRelations } from "../api/skills";
import type { SourceSummary } from "../api/sources";

export type GraphItem =
  | { id: string; kind: "skill"; skill: Skill }
  | { id: string; kind: "group"; group: GroupNode }
  | { id: string; kind: "source"; source: SourceSummary };

export interface GraphLink {
  from: string;
  to: string;
}

export interface SkillGraph {
  items: GraphItem[];
  links: GraphLink[];
}

export interface Placed {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const SKILL_SIZE: Record<Confidence, { width: number; height: number }> = {
  low: { width: 140, height: 40 },
  medium: { width: 165, height: 50 },
  high: { width: 190, height: 60 },
};
const GROUP_SIZE = { width: 160, height: 40 };
const SOURCE_SIZE = { width: 180, height: 40 };

export const skillNode = (skillId: string) => `skill:${skillId}`;
export const groupNode = (skillId: string) => `group:${skillId}`;
export const sourceNode = (sourceId: string) => `source:${sourceId}`;

export function buildSkillGraph(
  skills: Skill[],
  relations: SkillRelations,
  sources: SourceSummary[],
): SkillGraph {
  const shown = skills.filter((s) => !s.hidden);
  const own = new Set(shown.map((s) => s.skill_id));
  const idOf = (skillId: string) =>
    own.has(skillId) ? skillNode(skillId) : groupNode(skillId);

  const items: GraphItem[] = [
    ...shown.map((skill) => ({ id: skillNode(skill.skill_id), kind: "skill" as const, skill })),
    ...relations.groups
      .filter((group) => !own.has(group.skill_id))
      .map((group) => ({ id: groupNode(group.skill_id), kind: "group" as const, group })),
  ];
  const known = new Set(items.map((i) => i.id));
  const links: GraphLink[] = relations.relations
    .map((r) => ({ from: idOf(r.child_id), to: idOf(r.parent_id) }))
    .filter((l) => known.has(l.from) && known.has(l.to));

  const byId = new Map(sources.map((s) => [s.id, s]));
  const added = new Set<string>();
  for (const skill of shown) {
    const cited = new Set(skill.evidence.map((e) => e.source_id).filter((id) => id !== null));
    for (const sourceId of cited) {
      const source = byId.get(sourceId);
      if (!source) continue;
      if (!added.has(sourceId)) {
        added.add(sourceId);
        items.push({ id: sourceNode(sourceId), kind: "source", source });
      }
      links.push({ from: sourceNode(sourceId), to: skillNode(skill.skill_id) });
    }
  }
  return { items, links };
}

export function sizeOf(item: GraphItem): { width: number; height: number } {
  if (item.kind === "skill") return SKILL_SIZE[item.skill.confidence];
  return item.kind === "group" ? GROUP_SIZE : SOURCE_SIZE;
}

/** Top-left corner and size of every node, by id. */
export function layoutGraph(
  graph: SkillGraph,
  direction: "ltr" | "rtl",
): Map<string, Placed> {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: direction === "rtl" ? "RL" : "LR", nodesep: 16, ranksep: 90 });
  g.setDefaultEdgeLabel(() => ({}));
  // A copy per node: dagre writes the position into the object it is given.
  for (const item of graph.items) g.setNode(item.id, { ...sizeOf(item) });
  for (const link of graph.links) g.setEdge(link.from, link.to);
  dagre.layout(g);
  const placed = new Map<string, Placed>();
  for (const item of graph.items) {
    const { x, y, width, height } = g.node(item.id);
    placed.set(item.id, { x: x - width / 2, y: y - height / 2, width, height });
  }
  return placed;
}

/** Every item the given one leads to, following links (`up`) or against them. */
function reach(graph: SkillGraph, start: string, up: boolean): GraphItem[] {
  const next = new Map<string, string[]>();
  for (const { from, to } of graph.links) {
    const [a, b] = up ? [from, to] : [to, from];
    next.set(a, [...(next.get(a) ?? []), b]);
  }
  const seen = new Set<string>([start]);
  const todo = [start];
  while (todo.length > 0) {
    for (const id of next.get(todo.pop() as string) ?? []) {
      if (!seen.has(id)) {
        seen.add(id);
        todo.push(id);
      }
    }
  }
  seen.delete(start);
  return graph.items.filter((item) => seen.has(item.id));
}

/** The groups above a skill or group, nearest first in the graph's order. */
export function groupsAbove(graph: SkillGraph, id: string): GraphItem[] {
  return reach(graph, id, true).filter((item) => item.kind !== "source");
}

/** The user's skills under a group (at any depth), or supported directly by a source. */
export function skillsBelow(graph: SkillGraph, id: string): Skill[] {
  const items = id.startsWith("source:")
    ? graph.items.filter((item) => graph.links.some((l) => l.from === id && l.to === item.id))
    : reach(graph, id, false);
  return items.filter((item) => item.kind === "skill").map((item) => item.skill);
}

/** The sources a skill's evidence comes from. */
export function sourcesOf(graph: SkillGraph, id: string): SourceSummary[] {
  return graph.links
    .filter((l) => l.to === id && l.from.startsWith("source:"))
    .map((l) => graph.items.find((item) => item.id === l.from))
    .filter((item) => item?.kind === "source")
    .map((item) => (item as { source: SourceSummary }).source);
}
