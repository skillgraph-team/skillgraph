/**
 * Skills screen (/skills, logged-in users only): the user's skills grouped by status
 * (as shown to the student: skills/shownStatus.ts), strongest first, then the hidden ones. Each skill opens its reason and evidence
 * (components/SkillCard.tsx). "Build my profile" builds the skills from all the user's
 * sources with the rules (POST /skills/build); "Rebuild with the AI agents" starts the
 * agents' build in the background (POST /runs, M6.4) and opens its timeline (M6.5). The
 * page says which system built the skills, with a link to the agents' run, and links to
 * the skill graph (/skills/graph, M16.4). Above the groups, the CV compared with the code
 * (components/CodeCheckSection.tsx, M18.5).
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { startRun } from "../api/runs";
import {
  buildSkills,
  listSkills,
  type Skill,
} from "../api/skills";
import { CodeCheckSection } from "../components/CodeCheckSection";
import { SkillCard } from "../components/SkillCard";
import { SHOWN_STATUSES, shownStatus } from "../skills/shownStatus";

export function SkillsPage() {
  const { t } = useTranslation();
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [building, setBuilding] = useState(false);
  const navigate = useNavigate();

  const load = useCallback((loading: Promise<Skill[]>) => {
    loading
      .then((loaded) => {
        setSkills(loaded);
        setFailure(null);
      })
      .catch((error: unknown) => setFailure(errorKey(error)))
      .finally(() => setBuilding(false));
  }, []);

  useEffect(() => load(listSkills()), [load]);

  function build() {
    setBuilding(true);
    load(buildSkills());
  }

  async function buildWithAgents() {
    setFailure(null);
    try {
      const { id } = await startRun("build_profile");
      void navigate(`/runs/${encodeURIComponent(id)}`);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  function replace(changed: Skill) {
    setSkills(
      (current) =>
        current?.map((s) => (s.id === changed.id ? changed : s)) ?? null,
    );
  }

  const builtBy = skills?.[0]?.produced_by;
  const runId = skills?.find((s) => s.agent_run_id)?.agent_run_id;
  const shown = skills?.filter((s) => !s.hidden) ?? [];
  const hidden = skills?.filter((s) => s.hidden) ?? [];
  const groups = [
    ...SHOWN_STATUSES.map((status) => ({
      key: status,
      title: t(`skills.group.${status}`),
      items: shown.filter((s) => shownStatus(s) === status),
    })),
    { key: "hidden", title: t("skills.group.hidden"), items: hidden },
  ].filter((g) => g.items.length > 0);

  return (
    <main className="profile-page">
      <h1>{t("skills.title")}</h1>
      <p>{t("skills.intro")}</p>
      <div className="buttons">
        <button className="primary" type="button" disabled={building} onClick={build}>
          {t("skills.build")}
        </button>
        <button type="button" onClick={() => void buildWithAgents()}>
          {t("skills.rebuild_agents")}
        </button>
        {building && <span className="loading" role="status">{t("skills.building")}</span>}
      </div>
      <p className="dates">{t("skills.agents_intro")}</p>
      {builtBy && (
        <p>
          <span>{t(`skills.built_by.${builtBy}`)}</span>
          {runId && (
            <>
              {" · "}
              <Link to={`/runs/${encodeURIComponent(runId)}`}>
                {t("skills.see_run")}
              </Link>
            </>
          )}
        </p>
      )}
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!skills && !failure && <p className="loading" role="status">{t("skills.loading")}</p>}
      {skills && skills.length === 0 && <p className="empty-state">{t("skills.empty")}</p>}
      {shown.length > 0 && (
        <p>
          <Link to="/skills/graph">{t("skill_graph.open")}</Link>
        </p>
      )}
      {skills && shown.length > 0 && (
        <CodeCheckSection
          skills={skills}
          build={
            skills.some((s) => s.produced_by === "multi_agent") // never replace the agents' profile by the rules'
              ? {
                  label: t("skills.rebuild_agents"),
                  disabled: false,
                  start: () => void buildWithAgents(),
                }
              : { label: t("skills.build"), disabled: building, start: build }
          }
        />
      )}
      {groups.map((g) => (
        <section
          key={g.key}
          className={`card entry-section skill-group skill-group-${g.key}`}
          aria-labelledby={`group-${g.key}`}
        >
          <h2 id={`group-${g.key}`}>{`${g.title} (${g.items.length})`}</h2>
          {g.key === "described_on_cv" && (
            <p className="hint">{t("skills.described_on_cv_why")}</p>
          )}
          <ul className="entries">
            {g.items.map((s) => (
              <SkillCard key={s.id} skill={s} onChanged={replace} />
            ))}
          </ul>
        </section>
      ))}
    </main>
  );
}
