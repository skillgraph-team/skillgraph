/**
 * One match as a map (M20.1), on the match page: the student's sources → the skills the
 * posting asks for → the posting (graph/matchMap.ts, drawn by GraphCanvas.tsx). Each
 * skill says its group in words as well as by colour. Selecting a box lights up what it
 * is connected to; selecting it again stops. The lists below the map say the same, with
 * the evidence itself.
 *
 * Loads GET /sources for the sources' names.
 */
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import type { MatchDetail } from "../api/matches";
import { listSources, type SourceSummary } from "../api/sources";
import { buildMatchMap, layoutMatchMap, type MapItem } from "../graph/matchMap";
import { useSkillNames } from "../i18n/skillNames";
import { type CanvasBox, GraphCanvas } from "./GraphCanvas";

export function MatchMap({ match }: { match: MatchDetail }) {
  const { t, i18n } = useTranslation();
  const { name } = useSkillNames();
  const [sources, setSources] = useState<SourceSummary[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const direction = i18n.dir() === "rtl" ? "rtl" : "ltr";

  useEffect(() => {
    let active = true;
    listSources()
      .then((loaded) => active && setSources(loaded))
      .catch((error: unknown) => active && setFailure(errorKey(error)));
    return () => {
      active = false;
    };
  }, []);

  const map = useMemo(
    () => (sources ? buildMatchMap(match.skills, sources) : null),
    [match.skills, sources],
  );
  const placed = useMemo(() => (map ? layoutMatchMap(map, direction) : null), [map, direction]);

  function box(item: MapItem): CanvasBox {
    if (item.kind === "posting") {
      return {
        id: item.id,
        label: match.opportunity.title,
        detail: t("matches.map.posting"),
        className: "graph-node-posting",
      };
    }
    if (item.kind === "source") {
      return {
        id: item.id,
        label: item.source.title,
        detail: t(`sources.kind.${item.source.kind}`),
        className: "graph-node-source",
      };
    }
    const { skill } = item;
    const group = t(`matches.group.${skill.group}`);
    return {
      id: item.id,
      label: name(skill),
      detail:
        skill.importance === "nice_to_have" ? `${group} · ${t("matches.nice_to_have")}` : group,
      className: `graph-node-${skill.group}`,
    };
  }

  if (match.skills.length === 0) return null;
  return (
    <section className="card entry-section" aria-labelledby="match-map">
      <h2 id="match-map">{t("matches.map.title")}</h2>
      <p className="hint">{t("matches.map.legend")}</p>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!map && !failure && <p className="loading" role="status">{t("sources.list.loading")}</p>}
      {map && placed && (
        <GraphCanvas
          label={t("matches.map.label")}
          boxes={map.items.map(box)}
          links={map.links}
          placed={placed}
          direction={direction}
          selectedId={selectedId}
          onSelect={(id) => setSelectedId((current) => (current === id ? null : id))}
          embedded
        />
      )}
    </section>
  );
}
