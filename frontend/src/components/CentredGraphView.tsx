/**
 * The skill graph with the student in the centre (M20.2): the better supported a skill
 * is, the closer it is (graph/centred.ts); GraphCanvas.tsx draws it. Colours are those of
 * the column view. Each box shows one line, so its status is said to screen readers and
 * in a tooltip, and by the ring it is on.
 */
import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { buildCentred, layoutCentred, YOU } from "../graph/centred";
import type { GraphItem, SkillGraph } from "../graph/skillGraph";
import { shownStatus } from "../skills/shownStatus";
import { GraphCanvas } from "./GraphCanvas";

interface Props {
  graph: SkillGraph;
  direction: "ltr" | "rtl";
  labelOf: (item: GraphItem) => string;
  detailOf: (item: GraphItem) => string;
  selectedId: string | null;
  onSelect: (id: string) => void;
}

export function CentredGraphView({ graph, direction, labelOf, detailOf, selectedId, onSelect }: Props) {
  const { t } = useTranslation();
  const centred = useMemo(() => buildCentred(graph), [graph]);
  const placed = useMemo(() => layoutCentred(centred), [centred]);
  return (
    <GraphCanvas
      label={t("skill_graph.graph_label")}
      boxes={[
        { id: YOU, label: t("skill_graph.you"), detail: "", className: "graph-node-posting graph-node-you" },
        ...centred.items.map((item) => ({
          id: item.id,
          label: labelOf(item),
          detail: detailOf(item),
          className:
            item.kind === "skill"
              ? `graph-node-skill graph-node-${shownStatus(item.skill)}`
              : "graph-node-source",
        })),
      ]}
      links={centred.links}
      placed={placed}
      direction={direction}
      selectedId={selectedId}
      onSelect={onSelect}
      centred
    />
  );
}
