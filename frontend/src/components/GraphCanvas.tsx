/**
 * The canvas every graph is drawn on (M16.4, shared since M20.1), with React Flow
 * (@xyflow/react): the skill graph (SkillGraphView.tsx, CentredGraphView.tsx) and the match map (MatchMap.tsx).
 * The caller gives the boxes, already placed, and the links between them.
 *
 * - Each box is a real <button>: Tab reaches it, Enter or Space selects it (`onSelect`).
 *   React Flow's own node focus, dragging, selection and connecting are off: the graphs
 *   are for reading.
 * - A tooltip gives the whole name and second line, which can be cut off in the box.
 * - While a box is selected, what it isn't connected to is dimmed (graph/links.ts).
 * - The canvas keeps left-to-right coordinates (`dir="ltr"`); the caller mirrors the
 *   layout instead, and each box's text follows the interface direction.
 * - `embedded`: the graph is one part of a longer page, so the mouse wheel scrolls the
 *   page instead of zooming, and the canvas is less tall.
 * - `centred`: the links are straight and run between the middles of the boxes, behind
 *   them, for a graph drawn around its centre; the second line is only in the
 *   tooltip and for screen readers.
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

import type { Placed } from "../graph/columns";
import { connected, type GraphLink } from "../graph/links";

export interface CanvasBox {
  id: string;
  label: string;
  /** A short second line, e.g. the status. */
  detail: string;
  /** Its style, e.g. `graph-node-source` (components.css). */
  className: string;
}

interface BoxData extends Record<string, unknown> {
  box: CanvasBox;
  selected: boolean;
  dim: boolean;
  centred: boolean;
  direction: "ltr" | "rtl";
  onSelect: (id: string) => void;
}

type BoxNode = Node<BoxData, "box">;

function BoxView({ data }: NodeProps<BoxNode>) {
  const { box, direction } = data;
  const start = direction === "rtl" ? Position.Right : Position.Left;
  const end = direction === "rtl" ? Position.Left : Position.Right;
  return (
    <>
      <Handle type="target" position={start} isConnectable={false} />
      <button
        type="button"
        className={`graph-node ${box.className}${data.dim ? " graph-node-dim" : ""}`}
        dir={direction}
        aria-pressed={data.selected}
        title={box.detail ? `${box.label}: ${box.detail}` : undefined}
        onClick={() => data.onSelect(box.id)}
      >
        <span className="graph-node-label" dir="auto">{box.label}</span>
        {box.detail && <span className={data.centred ? "visually-hidden" : "graph-node-detail"}>{box.detail}</span>}
      </button>
      <Handle type="source" position={end} isConnectable={false} />
    </>
  );
}

const NODE_TYPES = { box: BoxView };

interface Props {
  /** The canvas's name for screen readers. */
  label: string;
  boxes: CanvasBox[];
  /** `gap`: drawn dashed (a missing skill). */
  links: (GraphLink & { gap?: boolean })[];
  placed: Map<string, Placed>;
  direction: "ltr" | "rtl";
  selectedId: string | null;
  onSelect: (id: string) => void;
  embedded?: boolean;
  centred?: boolean;
}

export function GraphCanvas({
  label,
  boxes,
  links,
  placed,
  direction,
  selectedId,
  onSelect,
  embedded = false,
  centred = false,
}: Props) {
  const { t } = useTranslation();
  const lit = useMemo(
    () => (selectedId === null ? null : connected(links, selectedId)),
    [links, selectedId],
  );

  const nodes: BoxNode[] = boxes.map((box) => {
    const p = placed.get(box.id) ?? { x: 0, y: 0, width: 160, height: 40 };
    return {
      id: box.id,
      type: "box",
      position: { x: p.x, y: p.y },
      width: p.width,
      height: p.height,
      style: { width: p.width, height: p.height },
      data: {
        box,
        selected: box.id === selectedId,
        dim: lit !== null && !lit.has(box.id),
        centred,
        direction,
        onSelect,
      },
    };
  });
  const edges: Edge[] = links.map((link) => {
    const classes = link.gap ? ["graph-edge-gap"] : [];
    if (lit) {
      classes.push(lit.has(link.from) && lit.has(link.to) ? "graph-edge-lit" : "graph-edge-dim");
    }
    return {
      id: `${link.from}>${link.to}`,
      type: centred ? "straight" : "default",
      source: link.from,
      target: link.to,
      className: classes.join(" "),
    };
  });

  const hint = t("skill_graph.select_hint");
  return (
    <div
      className={[
        "skill-graph",
        embedded && "skill-graph-embedded",
        centred && "skill-graph-centred",
      ].filter(Boolean).join(" ")}
      dir="ltr"
      role="group"
      aria-label={label}
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={NODE_TYPES}
        fitView
        minZoom={0.1}
        zoomOnScroll={!embedded}
        preventScrolling={!embedded}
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
