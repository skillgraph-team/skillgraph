/**
 * "Your CV and your code" on the skills screen (M18.5, D-048): the skills in three groups,
 * from each skill's `code_check` (docs/design/evidence-model.md section 11): backed by the
 * code, only on the CV, in the code but missing from the CV. Each group says what to do.
 * Skills the repositories only mention (`trace_only`) are named apart, in the CV group.
 *
 * Left out: hidden skills, those the user says are wrong (matching leaves them out too),
 * and those code can't show (`not_checkable`). Without an imported repository it invites
 * the user to connect GitHub instead; when no build has read the repositories since they were
 * imported, it says so and offers to build the profile.
 */
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import type { CodeCheck, Skill } from "../api/skills";
import { useSkillNames } from "../i18n/skillNames";

interface Props {
  skills: Skill[];
  /** What builds the profile again, and its label: the rules' or the agents' build. */
  build: { label: string; disabled: boolean; start(): void };
}

export function CodeCheckSection({ skills, build }: Props) {
  const { t } = useTranslation();
  const { list } = useSkillNames();
  const repos = skills[0]?.repos ?? "none"; // the same on every skill
  const shown = skills.filter((s) => !s.hidden && !s.disputed);
  const having = (check: CodeCheck) => shown.filter((s) => s.code_check === check);
  const traces = having("trace_only");
  const groups = [
    { key: "backed", items: having("backed_by_code"), traces: [] },
    { key: "cv", items: having("cv_only"), traces },
    { key: "code", items: having("code_only"), traces: [] },
  ] as const;

  return (
    <section className="card entry-section" aria-labelledby="code-check">
      <h2 id="code-check">{t("skills.code_check.title")}</h2>
      {repos === "read" && (
        <>
          {groups.map((g) => {
            const count = g.items.length + g.traces.length;
            return (
              <div key={g.key} className="code-check-group">
                <h3>{`${t(`skills.code_check.${g.key}.title`)} (${count})`}</h3>
                {g.items.length > 0 && <p>{list([...g.items])}</p>}
                {g.traces.length > 0 && (
                  <p>{t("skills.code_check.cv.trace", { skills: list([...g.traces]) })}</p>
                )}
                {count > 0 && <p className="hint">{t(`skills.code_check.${g.key}.advice`)}</p>}
              </div>
            );
          })}
          <p className="hint">{t("skills.code_check.limit")}</p>
        </>
      )}
      {repos === "not_read" && (
        <>
          <p>{t("skills.code_check.not_read")}</p>
          <p>
            <button type="button" disabled={build.disabled} onClick={build.start}>
              {build.label}
            </button>
          </p>
        </>
      )}
      {repos === "none" && (
        <>
          <p>{t("skills.code_check.connect")}</p>
          <p className="hint">{t("skills.code_check.limit")}</p>
          <p>
            <Link className="button" to="/sources">
              {t("skills.code_check.connect_link")}
            </Link>
          </p>
        </>
      )}
    </section>
  );
}
