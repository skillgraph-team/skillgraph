/**
 * Ask a candidate to get in touch (M14.6, docs/design/sharing.md §5): a message (up to
 * 1000 characters) and, optionally, which approved posting it's about. Once sent, the
 * form is replaced by a confirmation and a link to the sent requests. A second request
 * while one is pending is refused (`already_requested`).
 */
import { type FormEvent, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import type { Posting } from "../api/organizations";
import { requestContact } from "../api/recruiting";

const MAX_MESSAGE = 1000;

interface Props {
  orgId: string;
  code: string;
  postings: Posting[];
}

export function ContactForm({ orgId, code, postings }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const [message, setMessage] = useState("");
  const [posting, setPosting] = useState("");
  const [sent, setSent] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  async function send(event: FormEvent) {
    event.preventDefault();
    setFailure(null);
    try {
      await requestContact(orgId, code, message.trim(), posting || null);
      setSent(true);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  const sentLink = (
    <Link to={`/organizations/${encodeURIComponent(orgId)}/contacts`}>
      {t("recruiting.sent_link")}
    </Link>
  );
  return (
    <section className="card stack" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{t("recruiting.contact_title")}</h2>
      <p className="hint">{t("recruiting.contact_intro")}</p>
      {sent ? (
        <>
          <p className="alert alert-success" role="status">{t("recruiting.sent")}</p>
          {sentLink}
        </>
      ) : (
        <form className="stack" onSubmit={(event) => void send(event)}>
          <div className="field">
            <label className="required" htmlFor={`${id}-message`}>{t("recruiting.message")}</label>
            <textarea
              id={`${id}-message`}
              required
              dir="auto"
              maxLength={MAX_MESSAGE}
              rows={5}
              value={message}
              aria-describedby={`${id}-hint`}
              onChange={(event) => setMessage(event.target.value)}
            />
            <p className="hint" id={`${id}-hint`}>{t("recruiting.message_hint")}</p>
          </div>
          {postings.length > 0 && (
            <div className="field">
              <label htmlFor={`${id}-posting`}>{t("recruiting.about_posting")}</label>
              <select
                id={`${id}-posting`}
                value={posting}
                onChange={(event) => setPosting(event.target.value)}
              >
                <option value="">{t("recruiting.no_posting")}</option>
                {postings.map((p) => (
                  <option key={p.id} value={p.id}>{p.title}</option>
                ))}
              </select>
            </div>
          )}
          {failure && <p className="form-error" role="alert">{t(failure)}</p>}
          <div className="buttons">
            <button type="submit" className="primary" disabled={!message.trim()}>
              {t("recruiting.send")}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
