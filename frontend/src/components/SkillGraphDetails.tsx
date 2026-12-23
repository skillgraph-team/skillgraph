/**
 * The panel beside the skill graph (M16.4): what the selected node is.
 * - A skill: the groups it belongs to, then its card (components/SkillCard.tsx) with its
 *   status, reason and every piece of evidence, and the usual corrections.
 * - A group: the user's skills in it, at any depth.
 * - A source: its kind and the skills it supports.
 * The panel is a live region, so a screen reader hears the new selection.
 */
import { useTranslation } from "react-i18next";

import type { Skill } from "../api/skills";
import { type GraphItem, groupsAbove, type SkillGraph, skillsBelow } from "../graph/skillGraph";
import { useSkillNames } from "../i18n/skillNames";
import { shownStatus } from "../skills/shownStatus";
import { SkillCard } from "./SkillCard";

interface Props {
  graph: SkillGraph;
  item: GraphItem | null;
  onChanged(skill: Skill): void;
}

export function SkillGraphDetails({ graph, item, onChanged }: Props) {
  const { t } = useTranslation();
  const { name, list } = useSkillNames();

  function skillList(skills: Skill[]) {
    return (
      <ul>
        {skills.map((s) => (
          <li key={s.id}>
            {name(s)} <span className={`badge badge-${shownStatus(s)}`}>{t(`skills.status.${shownStatus(s)}`)}</span>
          </li>
        ))}
      </ul>
    );
  }

  let body;
  if (item === null) {
    body = <p className="empty-state">{t("skill_graph.select_hint")}</p>;
  } else if (item.kind === "skill") {
    const groups = groupsAbove(graph, item.id).map((g) =>
      g.kind === "skill" ? g.skill : g.kind === "group" ? g.group : null,
    );
    const named = groups.filter((g) => g !== null);
    body = (
      <>
        <p>
          {named.length > 0
            ? t("skill_graph.part_of", { groups: list(named) })
            : t("skill_graph.no_group")}
        </p>
        <ul className="entries">
          <SkillCard key={item.skill.id} skill={item.skill} onChanged={onChanged} />
        </ul>
      </>
    );
  } else if (item.kind === "group") {
    body = (
      <>
        <h2>{name(item.group)}</h2>
        <h3>{t("skill_graph.skills_under")}</h3>
        {skillList(skillsBelow(graph, item.id))}
      </>
    );
  } else {
    body = (
      <>
        <h2 dir="auto">{item.source.title}</h2>
        <p>{t(`sources.kind.${item.source.kind}`)}</p>
        <h3>{t("skill_graph.skills_from")}</h3>
        {skillList(skillsBelow(graph, item.id))}
      </>
    );
  }

  return (
    <aside className="card skill-graph-details" aria-live="polite">
      {body}
    </aside>
  );
}
