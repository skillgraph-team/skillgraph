/**
 * The form for one employer posting (M13.8): new (`posting` absent) or editing one.
 * Sends `onSubmit(fields)`; the page calls the API and shows errors here via `failure`.
 * Posting texts are written in English or French (matching reads those two), and typed
 * with `dir="auto"` so they show in their own direction inside the Arabic interface.
 */
import { type FormEvent, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import type { ErrorKey } from "../api/errors";
import type { Posting, PostingFields } from "../api/organizations";

interface Props {
  posting?: Posting;
  failure: ErrorKey | null;
  onSubmit(fields: PostingFields): Promise<void>;
  onCancel?(): void;
}

export function PostingForm({ posting, failure, onSubmit, onCancel }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const [title, setTitle] = useState(posting?.title ?? "");
  const [kind, setKind] = useState<PostingFields["kind"]>(posting?.kind ?? "internship");
  const [description, setDescription] = useState(posting?.description ?? "");
  const [language, setLanguage] = useState<PostingFields["language"]>(posting?.language ?? "en");
  const [location, setLocation] = useState(posting?.location ?? "");
  const [url, setUrl] = useState(posting?.url ?? "");
  const [closesOn, setClosesOn] = useState(posting?.closes_on ?? "");
  const [sending, setSending] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setSending(true);
    await onSubmit({
      title: title.trim(),
      kind,
      description: description.trim(),
      language,
      location: location.trim() || null,
      url: url.trim() || null,
      closes_on: closesOn || null,
    });
    setSending(false);
  }

  const field = (name: string) => `${id}-${name}`;
  return (
    <form className="card stack" onSubmit={(event) => void submit(event)}>
      <h2>{t(posting ? "employer.edit_posting" : "employer.new_posting")}</h2>
      <p className="hint">{t("employer.review_note")}</p>
      <div className="field">
        <label className="required" htmlFor={field("title")}>{t("employer.fields.title")}</label>
        <input id={field("title")} dir="auto" required maxLength={200} value={title}
          onChange={(event) => setTitle(event.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={field("kind")}>{t("employer.fields.kind")}</label>
        <select id={field("kind")} value={kind}
          onChange={(event) => setKind(event.target.value as PostingFields["kind"])}>
          <option value="internship">{t("employer.fields.kind_internship")}</option>
          <option value="job">{t("employer.fields.kind_job")}</option>
        </select>
      </div>
      <div className="field">
        <label className="required" htmlFor={field("description")}>{t("employer.fields.description")}</label>
        <textarea id={field("description")} dir="auto" required rows={8} maxLength={20000}
          aria-describedby={field("description-hint")} value={description}
          onChange={(event) => setDescription(event.target.value)} />
        <p className="hint" id={field("description-hint")}>{t("employer.fields.description_hint")}</p>
      </div>
      <div className="field">
        <label htmlFor={field("language")}>{t("employer.fields.language")}</label>
        <select id={field("language")} value={language}
          onChange={(event) => setLanguage(event.target.value as PostingFields["language"])}>
          <option value="en">{t("employer.fields.language_en")}</option>
          <option value="fr">{t("employer.fields.language_fr")}</option>
        </select>
      </div>
      <div className="field">
        <label htmlFor={field("location")}>{t("employer.fields.location")}</label>
        <input id={field("location")} dir="auto" maxLength={200} value={location}
          onChange={(event) => setLocation(event.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={field("url")}>{t("employer.fields.url")}</label>
        <input id={field("url")} type="url" dir="ltr" value={url}
          onChange={(event) => setUrl(event.target.value)} />
      </div>
      <div className="field">
        <label htmlFor={field("closes")}>{t("employer.fields.closes_on")}</label>
        <input id={field("closes")} type="date" value={closesOn}
          onChange={(event) => setClosesOn(event.target.value)} />
      </div>
      {failure && <p className="form-error" role="alert">{t(failure)}</p>}
      <div className="buttons">
        <button className="primary" type="submit" disabled={sending}>
          {t(posting ? "employer.save" : "employer.submit")}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel}>
            {t("employer.cancel")}
          </button>
        )}
      </div>
    </form>
  );
}
