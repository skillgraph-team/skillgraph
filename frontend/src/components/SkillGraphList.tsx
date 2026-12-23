/**
 * The skill graph as a list (M16.4), for screen readers and anyone who prefers text: every
 * shown skill with its status, confidence, the groups it belongs to and the sources of
 * its evidence. Same data as the drawing (graph/skillGraph.ts), nothing left out.
 */
import { useTranslation } from "react-i18next";

import {
  groupsAbove,
  type SkillGraph,
  skillNode,
  sourcesOf,
} from "../graph/skillGraph";
import { useSkillNames } from "../i18n/skillNames";
import { shownStatus } from "../skills/shownStatus";

export function SkillGraphList({ graph }: { graph: SkillGraph }) {
  const { t } = useTranslation();
  const { name, list } = useSkillNames();
  const skills = graph.items.flatMap((item) => (item.kind === "skill" ? [item.skill] : []));

  return (
    <ul className="entries skill-graph-list">
      {skills.map((skill) => {
        const groups = groupsAbove(graph, skillNode(skill.skill_id)).flatMap((g) =>
          g.kind === "skill" ? [g.skill] : g.kind === "group" ? [g.group] : [],
        );
        const sources = sourcesOf(graph, skillNode(skill.skill_id)).map((s) => ({
          names: { en: s.title, fr: s.title, ar: s.title },
        }));
        return (
          <li key={skill.id} className="card">
            <h3>
              {name(skill)}{" "}
              <span className={`badge badge-${shownStatus(skill)}`}>
                {t(`skills.status.${shownStatus(skill)}`)}
              </span>
            </h3>
            <p>
              {t("skills.confidence_label", {
                level: t(`skills.confidence.${skill.confidence}`),
              })}
            </p>
            <p>
              {groups.length > 0
                ? t("skill_graph.part_of", { groups: list(groups) })
                : t("skill_graph.no_group")}
            </p>
            <p dir="auto">
              {sources.length > 0
                ? t("skill_graph.evidence_from", { sources: list(sources) })
                : t("skill_graph.no_source")}
            </p>
          </li>
        );
      })}
    </ul>
  );
}
