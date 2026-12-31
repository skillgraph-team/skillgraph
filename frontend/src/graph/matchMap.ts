/**
 * The match map (M20.1) as plain data: the student's sources → the skills a posting asks
 * for → the posting. No React here, so it's tested on its own (matchMap.test.ts).
 *
 * - Every asked skill is one box, in the order of the lists on the page: by group
 *   (matched, covered by an alternative, to strengthen, missing), required first.
 * - A source is there when a skill's evidence comes from it. Evidence without a source
 *   (typed by the student) or from a deleted one gives no box; the list says what it is.
 * - A missing skill's link to the posting is a `gap`, drawn dashed.
 */
import type { Group, MatchedSkill } from "../api/matches";
import type { SourceSummary } from "../api/sources";
import { layoutColumns, type Placed } from "./columns";
import type { GraphLink } from "./links";

export const GROUPS: Group[] = ["matched", "covered_by_alternative", "to_strengthen", "missing"];

export type MapItem =
  | { id: string; kind: "posting" }
  | { id: string; kind: "skill"; skill: MatchedSkill }
  | { id: string; kind: "source"; source: SourceSummary };

export interface MatchMapData {
  items: MapItem[];
  links: (GraphLink & { gap: boolean })[];
}

export const POSTING = "posting";
const SIZE = { width: 215, height: 48 };
/** Close columns: the page is narrow, and a wider map would shrink the text. */
const GAP = 45;

export function buildMatchMap(skills: MatchedSkill[], sources: SourceSummary[]): MatchMapData {
  const rank = (s: MatchedSkill) =>
    GROUPS.indexOf(s.group) * 2 + (s.importance === "required" ? 0 : 1);
  const ordered = [...skills].sort((a, b) => rank(a) - rank(b));
  const cited = new Set(ordered.map((s) => s.evidence?.source_id));
  const shown = sources.filter((s) => cited.has(s.id));
  const known = new Set(shown.map((s) => s.id));

  const links: MatchMapData["links"] = [];
  for (const s of ordered) {
    const id = `skill:${s.skill_id}`;
    const sourceId = s.evidence?.source_id;
    if (sourceId && known.has(sourceId)) {
      links.push({ from: `source:${sourceId}`, to: id, gap: false });
    }
    links.push({ from: id, to: POSTING, gap: s.group === "missing" });
  }
  return {
    items: [
      { id: POSTING, kind: "posting" },
      ...ordered.map((skill) => ({ id: `skill:${skill.skill_id}`, kind: "skill" as const, skill })),
      ...shown.map((source) => ({ id: `source:${source.id}`, kind: "source" as const, source })),
    ],
    links,
  };
}

export function layoutMatchMap(
  map: MatchMapData,
  direction: "ltr" | "rtl",
): Map<string, Placed> {
  return layoutColumns(new Map(map.items.map((i) => [i.id, SIZE])), map.links, direction, GAP);
}
