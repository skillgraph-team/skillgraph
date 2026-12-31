/**
 * The drawn skill graph (M16.4): positions come from `layoutGraph` (graph/skillGraph.ts):
 * sources, skills, then groups, mirrored for Arabic; GraphCanvas.tsx draws them. Skills
 * are coloured by status (the `--status-*` tokens, as the badges) and sized by
 * confidence; groups and sources have their own plain styles (components.css).
 */
import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { type GraphItem, layoutGraph, type SkillGraph } from "../graph/skillGraph";
import { shownStatus } from "../skills/shownStatus";
import { GraphCanvas } from "./GraphCanvas";

function classOf(item: GraphItem): string {
  return item.kind === "skill"
    ? `graph-node-skill graph-node-${shownStatus(item.skill)} graph-node-${item.skill.confidence}`
    : `graph-node-${item.kind}`;
}

interface Props {
  graph: SkillGraph;
  direction: "ltr" | "rtl";
  /** The node's name, and a short second line (status and confidence, or the kind). */
  labelOf: (item: GraphItem) => string;
  detailOf: (item: GraphItem) => string;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function SkillGraphView({ graph, direction, labelOf, detailOf, selectedId, onSelect }: Props) {
  const { t } = useTranslation();
  const placed = useMemo(() => layoutGraph(graph, direction), [graph, direction]);
  return (
    <GraphCanvas
      label={t("skill_graph.graph_label")}
      boxes={graph.items.map((item) => ({
        id: item.id,
        label: labelOf(item),
        detail: detailOf(item),
        className: classOf(item),
      }))}
      links={graph.links}
      placed={placed}
      direction={direction}
      selectedId={selectedId}
      onSelect={onSelect}
    />
  );
}
