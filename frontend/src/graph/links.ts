/**
 * Links between a graph's nodes, whatever the graph: what a node is connected to, for
 * lighting it up when it is selected (M20.1). Used by every drawing (GraphCanvas.tsx).
 */
export interface GraphLink {
  from: string;
  to: string;
}

/** The node itself, everything that leads to it and everything it leads to. */
export function connected(links: GraphLink[], id: string): Set<string> {
  const all = new Set([id]);
  for (const forward of [true, false]) {
    const seen = new Set([id]);
    const todo = [id];
    while (todo.length > 0) {
      const at = todo.pop();
      for (const { from, to } of links) {
        const [start, end] = forward ? [from, to] : [to, from];
        if (start === at && !seen.has(end)) {
          seen.add(end);
          all.add(end);
          todo.push(end);
        }
      }
    }
  }
  return all;
}
