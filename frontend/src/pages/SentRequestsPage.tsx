/**
 * Contact requests sent (/organizations/:orgId/contacts, members of a verified employer;
 * M14.6, docs/design/sharing.md §5): every request the organization sent, newest first,
 * by candidate code: waiting, accepted (with the name, email, and GitHub if the student
 * shared it), or "No answer", which is all the organization learns of a decline.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { listSentRequests, type SentRequest } from "../api/recruiting";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

export function SentRequestsPage() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const { orgId = "" } = useParams();
  const [sent, setSent] = useState<SentRequest[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    listSentRequests(orgId)
      .then(setSent)
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [orgId]);

  const candidates = `/organizations/${encodeURIComponent(orgId)}/candidates`;
  return (
    <main className="profile-page">
      <p>
        <Link to={candidates}>{t("recruiting.find")}</Link>
      </p>
      <h1>{t("recruiting.sent_title")}</h1>
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {sent?.length === 0 && <p className="empty-state">{t("recruiting.sent_none")}</p>}
      <ul className="entries">
        {sent?.map((r) => (
          <li key={r.id} className="entry stack">
            <strong>
              <Link to={`${candidates}/${encodeURIComponent(r.code)}`}>
                {t("recruiting.code", { code: r.code })}
              </Link>
            </strong>
            <span className="dates">
              {t("recruiting.sent_on", { date: formatDate(new Date(r.created_at), language) })}
            </span>
            <span>{t(`recruiting.status.${r.status}`)}</span>
            {r.contact && (
              <dl>
                {r.contact.name && (
                  <div><dt>{t("recruiting.name")}</dt><dd><bdi>{r.contact.name}</bdi></dd></div>
                )}
                <div>
                  <dt>{t("recruiting.email")}</dt>
                  <dd><a href={`mailto:${r.contact.email}`} dir="ltr">{r.contact.email}</a></dd>
                </div>
                {r.contact.github && (
                  <div>
                    <dt>{t("recruiting.github")}</dt>
                    <dd>
                      <a href={`https://github.com/${encodeURIComponent(r.contact.github)}`} target="_blank" rel="noreferrer" dir="ltr">
                        {r.contact.github}
                      </a>
                    </dd>
                  </div>
                )}
              </dl>
            )}
          </li>
        ))}
      </ul>
    </main>
  );
}
