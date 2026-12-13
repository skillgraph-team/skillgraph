/**
 * Moderation (/moderation, platform admins only; M13.8). Two queues:
 * - organizations waiting for verification: **Verify**;
 * - postings waiting for review, with their full text: **Publish**, or **Reject** with a
 *   reason chosen from the list (the employer sees it).
 * Each decision removes the item from its queue and says what was done. Anyone else
 * gets the backend's 403 `not_allowed` message; the menu doesn't show them the link.
 */
import { useCallback, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  approvePosting,
  listPendingPostings,
  listUnverifiedOrganizations,
  type Organization,
  type Posting,
  REJECTION_REASONS,
  type RejectionReason,
  rejectPosting,
  verifyOrganization,
} from "../api/organizations";

function PendingPosting({ posting, onDone }: { posting: Posting; onDone(message: string): void }) {
  const { t } = useTranslation();
  const id = useId();
  const [reason, setReason] = useState<RejectionReason>("spam");
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  async function decide(approve: boolean) {
    setFailure(null);
    try {
      if (approve) await approvePosting(posting.id);
      else await rejectPosting(posting.id, reason);
      onDone(t(approve ? "moderation.done_approved" : "moderation.done_rejected", { title: posting.title }));
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <li className="card stack">
      <h3 dir="auto">{posting.title}</h3>
      <p dir="auto">{posting.organization}{posting.location && ` · ${posting.location}`}</p>
      {posting.quality_flags?.map((flag) => (
        <p key={flag} className="alert alert-info">{t(`moderation.flag.${flag}` as "moderation.flag.short_description")}</p>
      ))}
      <p className="posting-text" dir="auto" lang={posting.language}>{posting.description}</p>
      {failure && <p className="form-error" role="alert">{t(failure)}</p>}
      <div className="buttons">
        <button className="primary" type="button" onClick={() => void decide(true)}>
          {t("moderation.approve")}
        </button>
        <label htmlFor={`${id}-reason`}>{t("moderation.reason")}</label>
        <select id={`${id}-reason`} value={reason}
          onChange={(event) => setReason(event.target.value as RejectionReason)}>
          {REJECTION_REASONS.map((r) => (
            <option key={r} value={r}>{t(`employer.reason.${r}`)}</option>
          ))}
        </select>
        <button className="danger" type="button" onClick={() => void decide(false)}>
          {t("moderation.reject")}
        </button>
      </div>
    </li>
  );
}

export function ModerationPage() {
  const { t } = useTranslation();
  const [organizations, setOrganizations] = useState<Organization[] | null>(null);
  const [postings, setPostings] = useState<Posting[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const reload = useCallback(() => {
    Promise.all([listUnverifiedOrganizations(), listPendingPostings()])
      .then(([orgs, list]) => {
        setOrganizations(orgs);
        setPostings(list);
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  useEffect(reload, [reload]);

  function finished(message: string) {
    setDone(message);
    reload();
  }

  async function verify(organization: Organization) {
    setFailure(null);
    try {
      await verifyOrganization(organization.id);
      finished(t("moderation.done_verified", { name: organization.name }));
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <main className="profile-page">
      <h1>{t("moderation.title")}</h1>
      <p>{t("moderation.intro")}</p>
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {done && <p className="alert alert-success" role="status">{done}</p>}
      {organizations && (
        <section className="card entry-section" aria-labelledby="moderation-orgs">
          <h2 id="moderation-orgs">{t("moderation.organizations")}</h2>
          {organizations.length === 0 && <p className="empty-state">{t("moderation.no_organizations")}</p>}
          <ul className="entries">
            {organizations.map((o) => (
              <li key={o.id} className="card">
                <h3 dir="auto">{o.name}</h3>
                <p>{t(`employer.kind.${o.kind}`)}</p>
                <button className="primary" type="button" onClick={() => void verify(o)}>
                  {t("moderation.verify")}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {postings && (
        <section className="card entry-section" aria-labelledby="moderation-postings">
          <h2 id="moderation-postings">{t("moderation.postings")}</h2>
          {postings.length === 0 && <p className="empty-state">{t("moderation.no_postings")}</p>}
          <ul className="entries">
            {postings.map((p) => (
              <PendingPosting key={p.id} posting={p} onDone={finished} />
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
