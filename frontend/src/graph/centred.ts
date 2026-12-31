/**
 * The skill graph with the student in the centre (M20.2), as plain data. No React here,
 * so it's tested on its own (centred.test.ts).
 *
 * The better a skill is supported, the closer it is to the centre (`RINGS`): assessed and
 * demonstrated, then what the student only describes or claims, then unverified. The
 * sources are the outer ring. The groups are left out: the column view shows them.
 *
 * A ring grows until none of its boxes touches another box, so nothing overlaps however
 * many skills there are. Each ring is turned half a step from the one inside it, so the
 * boxes don't line up behind one another.
 */
import { shownStatus } from "../skills/shownStatus";
import type { Placed, Size } from "./columns";
import type { GraphLink } from "./links";
import type { GraphItem, SkillGraph } from "./skillGraph";

export const YOU = "you";

type RingItem = Exclude<GraphItem, { kind: "group" }>;

export interface CentredGraph {
  items: RingItem[];
  links: GraphLink[];
}

export const RINGS: ReturnType<typeof shownStatus>[][] = [
  ["assessed", "demonstrated"],
  ["self_described", "claimed"],
  ["unverified"],
];

const BOX: Size = { width: 130, height: 36 };
const YOU_SIZE: Size = { width: 100, height: 48 };
const RING_GAP = 55;
const GROW = 10;

/** Skills → the student, and sources → skills. */
export function buildCentred(graph: SkillGraph): CentredGraph {
  const items = graph.items.filter((item): item is RingItem => item.kind !== "group");
  return {
    items,
    links: [
      ...graph.links.filter((l) => l.from.startsWith("source:")),
      ...items.filter((i) => i.kind === "skill").map((i) => ({ from: i.id, to: YOU })),
    ],
  };
}

function ringOf(item: RingItem): number {
  if (item.kind === "source") return RINGS.length;
  return RINGS.findIndex((statuses) => statuses.includes(shownStatus(item.skill)));
}

function touch(a: Placed, b: Placed): boolean {
  const margin = 8;
  return (
    a.x < b.x + b.width + margin &&
    b.x < a.x + a.width + margin &&
    a.y < b.y + b.height + margin &&
    b.y < a.y + a.height + margin
  );
}

/** `count` boxes spread evenly around ring number `r`. */
function ring(count: number, radius: number, r: number): Placed[] {
  return Array.from({ length: count }, (_, n) => {
    const angle = (2 * Math.PI * (n + r / 2)) / count - Math.PI / 2;
    return {
      x: Math.cos(angle) * radius - BOX.width / 2,
      y: Math.sin(angle) * radius - BOX.height / 2,
      ...BOX,
    };
  });
}

/** Top-left corner and size of every box, by id; the student is at (0, 0). */
export function layoutCentred(graph: CentredGraph): Map<string, Placed> {
  const you = { x: -YOU_SIZE.width / 2, y: -YOU_SIZE.height / 2, ...YOU_SIZE };
  const placed = new Map<string, Placed>([[YOU, you]]);
  let radius = 0;
  for (let r = 0; r <= RINGS.length; r++) {
    const items = graph.items.filter((item) => ringOf(item) === r);
    if (items.length === 0) continue;
    radius += RING_GAP;
    let boxes = ring(items.length, radius, r);
    const clash = () =>
      boxes.some((a, i) =>
        [...placed.values(), ...boxes.slice(i + 1)].some((b) => touch(a, b)));
    // Ends: a big enough ring has room for any number of boxes.
    while (clash()) {
      radius += GROW;
      boxes = ring(items.length, radius, r);
    }
    items.forEach((item, i) => placed.set(item.id, boxes[i] as Placed));
  }
  return placed;
}
