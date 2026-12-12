/**
 * Students per skill by status, as horizontal stacked bars (M15.5). Plain HTML, no chart
 * library: one bar per skill with a known total, longest first; segments claimed →
 * demonstrated → assessed in the ordinal blue ramp (`--chart-*` tokens, validated), then
 * the students whose status is hidden (a group under 10) as a grey hatch. The total is
 * written at the end of each bar; each segment has a tooltip (`title`) with its label and
 * count. A legend names every segment kind, and the same figures are in the table below
 * (components/AnalyticsTables.tsx), so nothing relies on colour alone.
 */
import type { CSSProperties } from "react";
import { useTranslation } from "react-i18next";

import type { SkillRow } from "../api/institutions";
import { useSkillNames } from "../i18n/skillNames";

const STATUSES = ["claimed", "demonstrated", "assessed"] as const;

export function SkillStatusChart({ rows }: { rows: SkillRow[] }) {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  const known = rows.filter((r) => r.total !== null);
  const max = Math.max(1, ...known.map((r) => r.total ?? 0));
  const label = (status: (typeof STATUSES)[number]) => t(`skills.group.${status}`);

  return (
    <figure className="bar-chart">
      <figcaption>
        <strong>{t("institution_dashboard.skills_title")}</strong>
        <ul className="chart-legend">
          {STATUSES.map((s) => (
            <li key={s}>
              <span className={`swatch swatch-${s}`} aria-hidden="true" />
              {label(s)}
            </li>
          ))}
          <li>
            <span className="swatch swatch-hidden" aria-hidden="true" />
            {t("institution_dashboard.hidden")}
          </li>
        </ul>
        <span className="hint">{t("institution_dashboard.skills_caveat")}</span>
      </figcaption>
      <div className="bars" aria-hidden="true">
        {known.map((row) => {
          const total = row.total ?? 0;
          const shown = STATUSES.reduce((sum, s) => sum + (row[s] ?? 0), 0);
          const hidden = total - shown;
          return (
            <div className="bar-row" key={row.skill_id}>
              <span className="bar-label">{name(row)}</span>
              <span className="bar-track">
                <span className="bar" style={{ "--fraction": total / max } as CSSProperties}>
                  {STATUSES.map((s) =>
                    row[s] ? (
                      <span
                        key={s}
                        className={`segment segment-${s}`}
                        style={{ flexGrow: row[s] ?? 0 }}
                        title={`${label(s)}: ${row[s]}`}
                      />
                    ) : null,
                  )}
                  {hidden > 0 && (
                    <span
                      className="segment segment-hidden"
                      style={{ flexGrow: hidden }}
                      title={`${t("institution_dashboard.hidden")}: ${t("institution_dashboard.too_few")}`}
                    />
                  )}
                </span>
                <span className="bar-value">{total}</span>
              </span>
            </div>
          );
        })}
      </div>
    </figure>
  );
}
