/**
 * "Roles you fit" on the Opportunities page (M21.1, D-053): the entry-level roles closest
 * to the user's profile (GET /roles), best first. Each shows its category word (never a
 * percentage, as a match), the skills the user has, those to gain, and their internships
 * of that kind. The first few are shown; a button shows the rest.
 *
 * It loads on its own, so a failure here doesn't hide the internships below. `refresh`
 * changes when the user was matched again: the internships under each role may differ.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { listRoles, type RoleFit } from "../api/roles";
import { useSkillNames } from "../i18n/skillNames";

const FIRST = 3;

function RoleCard({ role }: { role: RoleFit }) {
  const { t } = useTranslation();
  const { name, list } = useSkillNames();
  const required = [...role.to_strengthen, ...role.missing].filter(
    (s) => s.importance === "required",
  );
  return (
    <li className="entry role-card">
      <strong>{name(role)}</strong>
      <span className={`match-category match-${role.category}`}>
        {t(`matches.category.${role.category}`)}
      </span>
      {role.self_described_only && <span className="badge">{t("matches.self_described_only")}</span>}
      <span>
        {t("matches.required_covered", {
          matched: role.required_matched,
          total: role.required_total,
        })}
      </span>
      {role.matched.length > 0 && (
        <span>{t("matches.top_matched", { skills: list(role.matched) })}</span>
      )}
      {required.length > 0 && <span>{t("matches.top_gaps", { skills: list(required) })}</span>}
      {role.opportunities.length > 0 && (
        <div>
          <span>{t("roles.internships")}</span>
          <ul>
            {role.opportunities.map((o) => (
              <li key={o.id}>
                <Link to={`/matches/${encodeURIComponent(o.id)}`}>
                  <bdi>{o.title}</bdi>
                </Link>
                {" · "}
                <bdi>{o.organization}</bdi>
              </li>
            ))}
          </ul>
        </div>
      )}
    </li>
  );
}

export function LikelyRoles({ refresh }: { refresh: unknown }) {
  const { t } = useTranslation();
  const [roles, setRoles] = useState<RoleFit[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [all, setAll] = useState(false);

  useEffect(() => {
    let active = true;
    listRoles()
      .then((loaded) => {
        if (!active) return;
        setRoles(loaded);
        setFailure(null);
      })
      .catch((error: unknown) => active && setFailure(errorKey(error)));
    return () => {
      active = false;
    };
  }, [refresh]);

  return (
    <section className="card entry-section" aria-labelledby="likely-roles">
      <h2 id="likely-roles">{t("roles.title")}</h2>
      <p className="hint">{t("roles.intro")}</p>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      {!roles && !failure && <p className="loading" role="status">{t("roles.loading")}</p>}
      {roles && roles.length === 0 && (
        <p className="empty-state">
          {t("roles.empty")} <Link to="/skills">{t("roles.build")}</Link>
        </p>
      )}
      {roles && roles.length > 0 && (
        <ul className="entries" aria-label={t("roles.title")}>
          {(all ? roles : roles.slice(0, FIRST)).map((role) => (
            <RoleCard key={role.role_id} role={role} />
          ))}
        </ul>
      )}
      {roles && roles.length > FIRST && (
        <button type="button" aria-expanded={all} onClick={() => setAll(!all)}>
          {all ? t("roles.fewer") : t("roles.all", { total: roles.length })}
        </button>
      )}
    </section>
  );
}
