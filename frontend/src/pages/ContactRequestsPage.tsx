/**
 * Contact requests (/contact-requests, logged-in; M14.7, docs/design/sharing.md §5):
 * every request from an employer, newest first, with its message (in the language the
 * employer wrote it), the posting it's about, and its status. A pending one is accepted
 * (the consent box must be ticked; GitHub only if ticked too) or declined; an accepted
 * one can stop sharing the details. The list reloads after each answer.
 */
import { useCallback, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { ApiError } from "../api/client";
import { type ErrorKey, errorKey } from "../api/errors";
import {
  acceptContactRequest,
  type ContactRequest,
  declineContactRequest,
  listContactRequests,
  withdrawContactRequest,
} from "../api/privacy";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

type Failure = ErrorKey | "contact_requests.not_pending";

/** The backend's `not_pending` text is about postings; this page says it its own way. */
function failureKey(error: unknown): Failure {
  if (error instanceof ApiError && error.code === "not_pending") {
    return "contact_requests.not_pending";
  }
  return errorKey(error);
}

export function ContactRequestsPage() {
  const { t } = useTranslation();
  const [requests, setRequests] = useState<ContactRequest[] | null>(null);
  const [answered, setAnswered] = useState(false);
  const [failure, setFailure] = useState<Failure | null>(null);

  const load = useCallback(() => {
    listContactRequests()
      .then(setRequests)
      .catch((error: unknown) => setFailure(failureKey(error)));
  }, []);

  useEffect(load, [load]);

  async function act(answer: () => Promise<void>) {
    setFailure(null);
    setAnswered(false);
    try {
      await answer();
      setAnswered(true);
    } catch (error) {
      setFailure(failureKey(error));
    }
    load();
  }

  return (
    <main className="profile-page">
      <h1>{t("contact_requests.title")}</h1>
      <p>{t("contact_requests.intro")}</p>
      <p>
        <Link to="/privacy">{t("contact_requests.settings_link")}</Link>
      </p>
      {answered && <p className="alert alert-success" role="status">{t("contact_requests.answered")}</p>}
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {requests === null && !failure && <p className="loading" role="status">{t("contact_requests.loading")}</p>}
      {requests?.length === 0 && <p className="empty-state">{t("contact_requests.none")}</p>}
      <ul className="entries">
        {requests?.map((r) => (
          <RequestItem key={r.id} request={r} onAnswer={(answer) => void act(answer)} />
        ))}
      </ul>
    </main>
  );
}

function RequestItem({
  request,
  onAnswer,
}: {
  request: ContactRequest;
  onAnswer: (answer: () => Promise<void>) => void;
}) {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const id = useId();
  const [consent, setConsent] = useState(false);
  const [github, setGithub] = useState(false);
  const received = formatDate(new Date(request.created_at), language);
  const status =
    request.status === "accepted" && request.share_github ? "accepted_github" : request.status;

  return (
    <li className="entry stack" aria-labelledby={`${id}-from`}>
      <strong id={`${id}-from`}><bdi>{request.organization}</bdi></strong>
      <span className="dates">
        {request.status === "pending"
          ? t("contact_requests.dates", {
              received,
              until: formatDate(new Date(request.expires_at), language),
            })
          : t("contact_requests.received", { date: received })}
      </span>
      {request.posting && (
        <span>{t("contact_requests.about", { posting: request.posting })}</span>
      )}
      <blockquote dir="auto">{request.message}</blockquote>
      <p>{t(`contact_requests.status.${status}`)}</p>
      {request.status === "pending" && (
        <>
          <label className="checkbox">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            {t("sharing.contact_consent")}
          </label>
          <label className="checkbox">
            <input type="checkbox" checked={github} onChange={(e) => setGithub(e.target.checked)} />
            {t("contact_requests.share_github")}
          </label>
          <div className="buttons">
            <button
              type="button"
              className="primary"
              disabled={!consent}
              onClick={() => onAnswer(() => acceptContactRequest(request.id, github))}
            >
              {t("contact_requests.accept")}
            </button>
            <button type="button" onClick={() => onAnswer(() => declineContactRequest(request.id))}>
              {t("contact_requests.decline")}
            </button>
          </div>
          <p className="hint">{t("contact_requests.decline_hint")}</p>
        </>
      )}
      {request.status === "accepted" && (
        <div className="buttons">
          <button className="danger" type="button" onClick={() => onAnswer(() => withdrawContactRequest(request.id))}>
            {t("contact_requests.withdraw")}
          </button>
        </div>
      )}
    </li>
  );
}
