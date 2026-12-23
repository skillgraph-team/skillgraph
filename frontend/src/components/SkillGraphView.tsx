/**
 * The drawn skill graph (M16.4), with React Flow (@xyflow/react). Positions come from
 * `layoutGraph` (graph/skillGraph.ts): sources, skills, then groups, mirrored for Arabic.
 *
 * - Each node is a real <button>: Tab reaches it, Enter or Space selects it, and the page
 *   shows its details (`onSelect`). React Flow's own node focus, dragging, selection and
 *   connecting are off: the graph is for reading.
 * - Skills are coloured by status (the `--status-*` tokens, as the badges) and sized by
 *   confidence; groups and sources have their own plain styles (components.css).
 * - The canvas keeps left-to-right coordinates (`dir="ltr"`); the layout is mirrored
 *   instead, and each node's text follows the interface direction.
 * - React Flow's built-in labels (zoom buttons, etc.) are replaced with translations.
 */
import "@xyflow/react/dist/base.css";

import {
  Background,
  Controls,
  type Edge,
  Handle,
  type Node,
  type NodeProps,
  Position,
  ReactFlow,
} from "@xyflow/react";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";

import { type GraphItem, layoutGraph, type SkillGraph } from "../graph/skillGraph";
import { shownStatus } from "../skills/shownStatus";

interface ItemData extends Record<string, unknown> {
  item: GraphItem;
  label: string;
  detail: string;
  selected: boolean;
  direction: "ltr" | "rtl";
  onSelect: (item: GraphItem) => void;
}

type ItemNode = Node<ItemData, "item">;

function ItemNodeView({ data }: NodeProps<ItemNode>) {
  const { item, direction } = data;
  const classes = ["graph-node", `graph-node-${item.kind}`];
  if (item.kind === "skill") {
    classes.push(`graph-node-${shownStatus(item.skill)}`, `graph-node-${item.skill.confidence}`);
  }
  const start = direction === "rtl" ? Position.Right : Position.Left;
  const end = direction === "rtl" ? Position.Left : Position.Right;
  return (
    <>
      <Handle type="target" position={start} isConnectable={false} />
      <button
        type="button"
        className={classes.join(" ")}
        dir={direction}
        aria-pressed={data.selected}
        onClick={() => data.onSelect(item)}
      >
        <span className="graph-node-label">{data.label}</span>
        {data.detail && <span className="graph-node-detail">{data.detail}</span>}
      </button>
      <Handle type="source" position={end} isConnectable={false} />
    </>
  );
}

const NODE_TYPES = { item: ItemNodeView };

interface Props {
  graph: SkillGraph;
  direction: "ltr" | "rtl";
  /** The node's name, and a short second line (status and confidence, or the kind). */
  labelOf: (item: GraphItem) => string;
  detailOf: (item: GraphItem) => string;
  selectedId: string | null;
  onSelect: (item: GraphItem) => void;
}

export function SkillGraphView({ graph, direction, labelOf, detailOf, selectedId, onSelect }: Props) {
  const { t } = useTranslation();
  const placed = useMemo(() => layoutGraph(graph, direction), [graph, direction]);

  const nodes: ItemNode[] = graph.items.map((item) => {
    const p = placed.get(item.id) ?? { x: 0, y: 0, width: 160, height: 40 };
    return {
      id: item.id,
      type: "item",
      position: { x: p.x, y: p.y },
      width: p.width,
      height: p.height,
      style: { width: p.width, height: p.height },
      data: {
        item,
        label: labelOf(item),
        detail: detailOf(item),
        selected: item.id === selectedId,
        direction,
        onSelect,
      },
    };
  });
  const edges: Edge[] = graph.links.map((link) => ({
    id: `${link.from}>${link.to}`,
    source: link.from,
    target: link.to,
  }));

  const hint = t("skill_graph.select_hint");
  return (
    <div className="skill-graph" dir="ltr" role="group" aria-label={t("skill_graph.graph_label")}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        fitView
        minZoom={0.1}
        nodesDraggable={false}
        nodesConnectable={false}
        nodesFocusable={false}
        edgesFocusable={false}
        elementsSelectable={false}
        ariaLabelConfig={{
          "node.a11yDescription.default": hint,
          "node.a11yDescription.keyboardDisabled": hint,
          "edge.a11yDescription.default": hint,
          "controls.ariaLabel": t("skill_graph.controls.panel"),
          "controls.zoomIn.ariaLabel": t("skill_graph.controls.zoom_in"),
          "controls.zoomOut.ariaLabel": t("skill_graph.controls.zoom_out"),
          "controls.fitView.ariaLabel": t("skill_graph.controls.fit_view"),
          "handle.ariaLabel": t("skill_graph.controls.link"),
        }}
      >
        <Background />
        <Controls
          position={direction === "rtl" ? "bottom-right" : "bottom-left"}
          showInteractive={false}
        />
      </ReactFlow>
    </div>
  );
}
