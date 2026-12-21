/**
 * Adding a certificate (M12.8; backend M12.2, M12.3): a PDF or a photo, optionally backing
 * one of the education or experience entries typed in the profile. After the upload the
 * credential link is checked on the issuer's site (Credly, Coursera, Udemy; D-045) and the
 * result is shown: "link checked", "name or title differs", or "not checked". A checked
 * link raises confidence; it never makes a skill "assessed".
 */
import { type FormEvent, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { type Entry, getProfile } from "../api/profile";
import {
  type CertificateSource,
  checkCertificateLink,
  type LinkStatus,
  uploadCertificate,
} from "../api/sources";

const ACCEPT = ".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg";

interface Props {
  onUploaded(): void;
}

function label(entry: Entry): string {
  return [entry.degree ?? entry.role, entry.institution ?? entry.organization]
    .filter((part) => typeof part === "string" && part)
    .join(" · ");
}

export function CertificateUpload({ onUploaded }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  const [entry, setEntry] = useState("");
  const [education, setEducation] = useState<Entry[]>([]);
  const [experience, setExperience] = useState<Entry[]>([]);
  const [uploads, setUploads] = useState(0);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<{
    title: string;
    status: LinkStatus;
  } | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    getProfile()
      .then((profile) => {
        setEducation(profile.education);
        setExperience(profile.experience);
      })
      .catch(() => undefined); // no entries to offer; the upload still works
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setDone(null);
    setFailure(null);
    try {
      const [kind, entryId] = entry.split(":");
      let source: CertificateSource = await uploadCertificate(
        file,
        kind === "education"
          ? { education_id: entryId }
          : kind === "experience"
            ? { experience_id: entryId }
            : undefined,
      );
      if (source.details.link_status === "unchecked")
        source = await checkCertificateLink(source.id);
      setDone({
        title: source.title,
        status: source.details.link_status ?? "none",
      });
      setFile(null);
      setUploads((n) => n + 1);
      setEntry("");
      onUploaded();
    } catch (error) {
      setFailure(errorKey(error));
    }
    setBusy(false);
  }

  return (
    <form className="entry-form" onSubmit={(e) => void submit(e)}>
      <p>{t("sources.certificate.intro")}</p>
      <div className="field">
        <label htmlFor={`${id}-file`}>{t("sources.certificate.file")}</label>
        <input
          id={`${id}-file`}
          type="file"
          key={uploads} // a new input after each upload: the browser's file name is cleared
          accept={ACCEPT}
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </div>
      {(education.length > 0 || experience.length > 0) && (
        <div className="field">
          <label htmlFor={`${id}-entry`}>
            {t("sources.certificate.entry")}
          </label>
          <select
            id={`${id}-entry`}
            value={entry}
            onChange={(e) => setEntry(e.target.value)}
          >
            <option value="">{t("sources.certificate.no_entry")}</option>
            {education.map((e) => (
              <option key={e.id} value={`education:${e.id}`}>
                {label(e)}
              </option>
            ))}
            {experience.map((e) => (
              <option key={e.id} value={`experience:${e.id}`}>
                {label(e)}
              </option>
            ))}
          </select>
        </div>
      )}
      {busy && (
        <p className="loading" role="status">
          {t("sources.certificate.uploading")}
        </p>
      )}
      {done && (
        <p className="alert alert-success" role="status">
          {t("sources.certificate.added", { title: done.title })}{" "}
          {t(`sources.link_status.${done.status}`)}
        </p>
      )}
      {failure && (
        <p className="form-error" role="alert">
          {t(failure)}
        </p>
      )}
      <div className="buttons">
        <button className="primary" type="submit" disabled={busy || !file}>
          {t("sources.certificate.upload")}
        </button>
      </div>
    </form>
  );
}
