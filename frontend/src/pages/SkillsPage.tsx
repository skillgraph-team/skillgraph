/**
 * Skills screen (/skills, logged-in users only): the user's skills grouped by status,
 * strongest first, then the hidden ones. Each skill opens its reason and evidence
 * (components/SkillCard.tsx). "Build my profile" builds the skills from all the user's
 * sources with the rules (POST /skills/build).
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { buildSkills, listSkills, type Skill, type Status } from "../api/skills";
import { SkillCard } from "../components/SkillCard";

const GROUPS: Status[] = ["assessed", "demonstrated", "claimed", "unverified"];

export function SkillsPage() {
  const { t } = useTranslation();
  const [skills, setSkills] = useState<Skill[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [building, setBuilding] = useState(false);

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

  function replace(changed: Skill) {
    setSkills((current) => current?.map((s) => (s.id === changed.id ? changed : s)) ?? null);
  }

  const shown = skills?.filter((s) => !s.hidden) ?? [];
  const hidden = skills?.filter((s) => s.hidden) ?? [];
  const groups = [
    ...GROUPS.map((status) => ({
      key: status,
      title: t(`skills.group.${status}`),
      items: shown.filter((s) => s.status === status),
    })),
    { key: "hidden", title: t("skills.group.hidden"), items: hidden },
  ].filter((g) => g.items.length > 0);

  return (
    <main className="profile-page">
      <h1>{t("skills.title")}</h1>
      <p>{t("skills.intro")}</p>
      <div className="buttons">
        <button type="button" disabled={building} onClick={build}>
          {t("skills.build")}
        </button>
        {building && <span role="status">{t("skills.building")}</span>}
      </div>
      {failure && (
        <p className="form-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!skills && !failure && <p role="status">{t("skills.loading")}</p>}
      {skills && skills.length === 0 && <p>{t("skills.empty")}</p>}
      {groups.map((g) => (
        <section key={g.key} className="entry-section" aria-labelledby={`group-${g.key}`}>
          <h2 id={`group-${g.key}`}>{`${g.title} (${g.items.length})`}</h2>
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
