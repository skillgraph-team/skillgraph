/**
 * Places a graph's boxes in columns with dagre: each link goes one column further, left
 * to right, or right to left for Arabic (`rankdir` RL). Used by the skill graph and the
 * match map.
 */
import dagre from "@dagrejs/dagre";

import type { GraphLink } from "./links";

export interface Size {
  width: number;
  height: number;
}

export interface Placed extends Size {
  x: number;
  y: number;
}

/** Top-left corner and size of every box, by id; `gap` is the space between columns. */
export function layoutColumns(
  sizes: Map<string, Size>,
  links: GraphLink[],
  direction: "ltr" | "rtl",
  gap = 90,
): Map<string, Placed> {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: direction === "rtl" ? "RL" : "LR", nodesep: 16, ranksep: gap });
  g.setDefaultEdgeLabel(() => ({}));
  // A copy per box: dagre writes the position into the object it is given.
  for (const [id, size] of sizes) g.setNode(id, { ...size });
  for (const link of links) g.setEdge(link.from, link.to);
  dagre.layout(g);
  const placed = new Map<string, Placed>();
  for (const id of sizes.keys()) {
    const { x, y, width, height } = g.node(id);
    placed.set(id, { x: x - width / 2, y: y - height / 2, width, height });
  }
  return placed;
}
