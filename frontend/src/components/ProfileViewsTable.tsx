/**
 * Who viewed my profile (M14.7, docs/design/sharing.md §4): each organization that listed
 * the student in a search or opened their card in the last 12 months, how often, and the
 * last time, latest first. The employer only, never which of its members.
 */
import { useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { getProfileViews, type ProfileViews } from "../api/privacy";
import { formatDate, formatNumber } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";
import { TableScroll } from "./TableScroll";

export function ProfileViewsTable() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const id = useId();
  const [views, setViews] = useState<ProfileViews[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    getProfileViews()
      .then(setViews)
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  return (
    <section className="card stack" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{t("sharing.views_title")}</h2>
      <p className="hint">
        {t("sharing.views_kept")} {t("sharing.views_member_hint")}
      </p>
      {failure && <p className="form-error" role="alert">{t(failure)}</p>}
      {views?.length === 0 && <p className="empty-state">{t("sharing.views_none")}</p>}
      {views && views.length > 0 && (
        <TableScroll label={t("sharing.views_title")}>
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">{t("sharing.views_employer")}</th>
                <th scope="col">{t("sharing.views_viewed")}</th>
                <th scope="col">{t("sharing.views_listed")}</th>
                <th scope="col">{t("sharing.views_last")}</th>
              </tr>
            </thead>
            <tbody>
              {views.map((v, i) => (
                <tr key={`${String(i)}-${v.organization}`}>
                  <th scope="row"><bdi>{v.organization}</bdi></th>
                  <td>{formatNumber(v.viewed, language)}</td>
                  <td>{formatNumber(v.listed, language)}</td>
                  <td>{formatDate(new Date(v.last_at), language)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </TableScroll>
      )}
    </section>
  );
}
