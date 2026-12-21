/**
 * One organization's postings (/organizations/:orgId/postings; M13.8). Members see every
 * posting with its status (waiting for review, published, rejected with the reason,
 * withdrawn, closed). A verified employer's members also get the form for a new posting,
 * and can edit a posting (it goes back to review) or withdraw it (final, after a
 * confirmation). Unverified organizations see why they can't post yet.
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  editPosting,
  getOrganization,
  listPostings,
  type Organization,
  type Posting,
  type PostingFields,
  submitPosting,
  withdrawPosting,
} from "../api/organizations";
import { PostingForm } from "../components/PostingForm";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

export function OrganizationPostingsPage() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const { orgId = "" } = useParams();
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [postings, setPostings] = useState<Posting[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [formFailure, setFormFailure] = useState<ErrorKey | null>(null);
  const [editing, setEditing] = useState<Posting | null>(null);

  const reload = useCallback(() => {
    Promise.all([getOrganization(orgId), listPostings(orgId)])
      .then(([org, list]) => {
        setOrganization(org);
        setPostings(list);
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [orgId]);

  useEffect(reload, [reload]);

  const [created, setCreated] = useState(0);

  async function save(fields: PostingFields) {
    setFormFailure(null);
    try {
      if (editing) await editPosting(orgId, editing.id, fields);
      else {
        await submitPosting(orgId, fields);
        setCreated((n) => n + 1); // a fresh, empty form for the next posting
      }
      setEditing(null);
      reload();
    } catch (error) {
      setFormFailure(errorKey(error));
    }
  }

  async function withdraw(posting: Posting) {
    if (!window.confirm(t("employer.withdraw_confirm"))) return;
    setFailure(null);
    try {
      await withdrawPosting(orgId, posting.id);
      reload();
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  const canPost = organization?.verified === true && organization.kind === "employer";
  const date = (iso: string) => formatDate(new Date(`${iso}T00:00:00`), language);

  return (
    <main className="profile-page">
      <p>
        <Link to="/organizations">{t("employer.back")}</Link>
      </p>
      {organization && <h1 dir="auto">{t("employer.postings_title", { name: organization.name })}</h1>}
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {organization && !canPost && <p className="alert alert-info">{t("employer.cannot_post")}</p>}
      {postings?.length === 0 && <p className="empty-state">{t("employer.no_postings")}</p>}
      <ul className="entries">
        {postings?.map((p) => (
          <li key={p.id} className="card">
            <h2 dir="auto">{p.title}</h2>
            <p>
              <span className="badge">{t(`employer.status.${p.status}`)}</span>
              {p.closes_on && ` · ${t("employer.closes", { date: date(p.closes_on) })}`}
            </p>
            {p.rejection_reason && (
              <p>{t("employer.rejected_because", { reason: t(`employer.reason.${p.rejection_reason}`) })}</p>
            )}
            {canPost && p.status !== "withdrawn" && (
              <div className="buttons">
                <button type="button" onClick={() => setEditing(p)}>{t("employer.edit")}</button>
                <button className="danger" type="button" onClick={() => void withdraw(p)}>
                  {t("employer.withdraw")}
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {canPost && (
        <PostingForm
          key={editing?.id ?? `new-${created}`}
          posting={editing ?? undefined}
          failure={formFailure}
          onSubmit={save}
          onCancel={editing ? () => setEditing(null) : undefined}
        />
      )}
    </main>
  );
}
