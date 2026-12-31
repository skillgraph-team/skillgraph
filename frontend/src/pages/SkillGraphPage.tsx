/**
 * Skill graph screen (/skills/graph, logged-in users only; M16.4): the user's skills, the
 * skill-list groups they belong to (PostgreSQL → SQL → Databases) and the sources of their
 * evidence, drawn as a graph (components/SkillGraphView.tsx) or shown as a list
 * (components/SkillGraphList.tsx), or with the student in the centre
 * (components/CentredGraphView.tsx, M20.2). Selecting a node shows its details beside the graph
 * (components/SkillGraphDetails.tsx), where a skill can also be corrected as on /skills.
 *
 * Loads GET /skills, GET /skills/relations and GET /sources together. Hidden skills are
 * left out, as in matching.
 */
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { getSkillRelations, listSkills, type Skill, type SkillRelations } from "../api/skills";
import { listSources, type SourceSummary } from "../api/sources";
import { CentredGraphView } from "../components/CentredGraphView";
import { SkillGraphDetails } from "../components/SkillGraphDetails";
import { SkillGraphList } from "../components/SkillGraphList";
import { SkillGraphView } from "../components/SkillGraphView";
import { buildSkillGraph, type GraphItem } from "../graph/skillGraph";
import { useSkillNames } from "../i18n/skillNames";
import { shownStatus } from "../skills/shownStatus";

interface Loaded {
  skills: Skill[];
  relations: SkillRelations;
  sources: SourceSummary[];
}

export function SkillGraphPage() {
  const { t, i18n } = useTranslation();
  const { name } = useSkillNames();
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [view, setView] = useState<"graph" | "centred" | "list">("graph");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const direction = i18n.dir() === "rtl" ? "rtl" : "ltr";

  useEffect(() => {
    Promise.all([listSkills(), getSkillRelations(), listSources()])
      .then(([skills, relations, sources]) => setLoaded({ skills, relations, sources }))
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  const graph = useMemo(
    () => (loaded ? buildSkillGraph(loaded.skills, loaded.relations, loaded.sources) : null),
    [loaded],
  );
  const selected = graph?.items.find((item) => item.id === selectedId) ?? null;

  function replace(changed: Skill) {
    setLoaded((current) =>
      current && {
        ...current,
        skills: current.skills.map((s) => (s.id === changed.id ? changed : s)),
      },
    );
  }

  function labelOf(item: GraphItem) {
    if (item.kind === "skill") return name(item.skill);
    return item.kind === "group" ? name(item.group) : item.source.title;
  }

  function detailOf(item: GraphItem) {
    if (item.kind === "skill") {
      const level = t(`skills.confidence.${item.skill.confidence}`);
      return `${t(`skills.status.${shownStatus(item.skill)}`)} · ${t("skills.confidence_label", { level })}`;
    }
    return item.kind === "group"
      ? t("skill_graph.group")
      : t(`sources.kind.${item.source.kind}`);
  }

  const Drawing = view === "centred" ? CentredGraphView : SkillGraphView;
  const empty = graph !== null && !graph.items.some((item) => item.kind === "skill");

  return (
    <main className="skill-graph-page">
      <h1>{t("skill_graph.title")}</h1>
      <p>{t("skill_graph.intro")}</p>
      <p>
        <Link to="/skills">{t("skill_graph.back")}</Link>
      </p>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!graph && !failure && <p className="loading" role="status">{t("skills.loading")}</p>}
      {empty && <p className="empty-state">{t("skill_graph.empty")}</p>}
      {graph && !empty && (
        <>
          <div className="buttons" role="group" aria-label={t("skill_graph.view")}>
            <button type="button" aria-pressed={view === "graph"} onClick={() => setView("graph")}>
              {t("skill_graph.view_graph")}
            </button>
            <button type="button" aria-pressed={view === "centred"} onClick={() => setView("centred")}>
              {t("skill_graph.view_centred")}
            </button>
            <button type="button" aria-pressed={view === "list"} onClick={() => setView("list")}>
              {t("skill_graph.view_list")}
            </button>
          </div>
          {view !== "list" ? (
            <>
              <p className="hint">{t(view === "graph" ? "skill_graph.legend" : "skill_graph.legend_centred")}</p>
              <div className="skill-graph-layout">
                <Drawing
                  graph={graph}
                  direction={direction}
                  labelOf={labelOf}
                  detailOf={detailOf}
                  selectedId={selectedId}
                  onSelect={setSelectedId}
                />
                <SkillGraphDetails graph={graph} item={selected} onChanged={replace} />
              </div>
            </>
          ) : (
            <SkillGraphList graph={graph} />
          )}
        </>
      )}
    </main>
  );
}
