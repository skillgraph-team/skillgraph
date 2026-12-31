/**
 * A small version of the user's graph on the dashboard (M20.3): the student in the centre
 * with their strongest skills and the sources behind them, linking to the full graph
 * (/skills/graph). It is a picture: hidden from screen readers and the keyboard (`inert`),
 * since the skills card beside it says the same in words. Nothing is shown without skills.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { listSkills } from "../api/skills";
import { listSources } from "../api/sources";
import { buildSkillGraph, type GraphItem, type SkillGraph } from "../graph/skillGraph";
import { useSkillNames } from "../i18n/skillNames";
import { CentredGraphView } from "./CentredGraphView";

/** GET /skills gives them strongest first. */
const SHOWN = 8;

export function GraphPreview() {
  const { t, i18n } = useTranslation();
  const { name } = useSkillNames();
  const [graph, setGraph] = useState<SkillGraph | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([listSkills(), listSources()])
      .then(([skills, sources]) => {
        const best = skills.filter((s) => !s.hidden && !s.disputed).slice(0, SHOWN);
        if (active) setGraph(buildSkillGraph(best, { groups: [], relations: [] }, sources));
      })
      .catch((error: unknown) => active && setFailure(errorKey(error)));
    return () => {
      active = false;
    };
  }, []);

  if (!failure && (!graph || graph.items.length === 0)) return null;
  const labelOf = (item: GraphItem) =>
    item.kind === "skill" ? name(item.skill) : item.kind === "group" ? name(item.group) : item.source.title;
  return (
    <section className="card" aria-labelledby="dash-graph">
      <h2 id="dash-graph">{t("dashboard.graph.title")}</h2>
      {failure && <p className="form-error" role="alert">{t(failure)}</p>}
      {graph && (
        <div className="graph-preview" aria-hidden="true" inert>
          <CentredGraphView
            graph={graph}
            direction={i18n.dir() === "rtl" ? "rtl" : "ltr"}
            labelOf={labelOf}
            detailOf={() => ""}
            selectedId={null}
            onSelect={() => undefined}
          />
        </div>
      )}
      <p>
        <Link to="/skills/graph">{t("dashboard.graph.open")}</Link>
      </p>
    </section>
  );
}
