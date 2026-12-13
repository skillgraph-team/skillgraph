/**
 * The dashboard's figures as tables (M15.5): students per skill and status (the chart's
 * data, for screen readers, print and checking), and each posting's gaps. A hidden count
 * reads "too few students", never a number.
 */
import { useTranslation } from "react-i18next";

import type { PostingGaps, SkillRow } from "../api/institutions";
import { useSkillNames } from "../i18n/skillNames";
import { TableScroll } from "./TableScroll";

function Count({ value }: { value: number | null }) {
  const { t } = useTranslation();
  return value === null ? <span className="hint">{t("institution_dashboard.too_few")}</span> : <>{value}</>;
}

export function SkillsTable({ rows }: { rows: SkillRow[] }) {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  return (
    <TableScroll label={t("institution_dashboard.skills_title")}>
      <table className="data-table">
        <caption>{t("institution_dashboard.skills_title")}</caption>
        <thead>
          <tr>
            <th scope="col">{t("institution_dashboard.skill")}</th>
            <th scope="col">{t("institution_dashboard.total")}</th>
            <th scope="col">{t("skills.group.claimed")}</th>
            <th scope="col">{t("skills.group.demonstrated")}</th>
            <th scope="col">{t("skills.group.assessed")}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.skill_id}>
              <th scope="row">{name(r)}</th>
              <td><Count value={r.total} /></td>
              <td><Count value={r.claimed} /></td>
              <td><Count value={r.demonstrated} /></td>
              <td><Count value={r.assessed} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroll>
  );
}

export function GapsTable({ posting }: { posting: PostingGaps }) {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  return (
    <TableScroll label={t("institution_dashboard.gaps_title", { title: posting.title })}>
      <table className="data-table">
        <caption>
          <bdi>{t("institution_dashboard.gaps_title", { title: posting.title })}</bdi>
        </caption>
        <thead>
          <tr>
            <th scope="col">{t("institution_dashboard.skill")}</th>
            <th scope="col">{t("institution_dashboard.matched")}</th>
            <th scope="col">{t("institution_dashboard.to_strengthen")}</th>
            <th scope="col">{t("institution_dashboard.missing")}</th>
          </tr>
        </thead>
        <tbody>
          {posting.skills.map((g) => (
            <tr key={g.skill_id}>
              <th scope="row">{name(g)}</th>
              <td><Count value={g.matched} /></td>
              <td><Count value={g.to_strengthen} /></td>
              <td><Count value={g.missing} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </TableScroll>
  );
}
