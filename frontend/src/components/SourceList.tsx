/**
 * The list of the user's sources, newest first, each with its kind, detected language,
 * a certificate's link check (M12.8) and date, and a delete button that asks to confirm.
 * Repo and portfolio titles link to the repo or the site. A repo also says whose it is and
 * how much of it is the user's (RepoFactLines, M18.4).
 */
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { deleteSource, type SourceSummary } from "../api/sources";
import { formatDate } from "../i18n/format";
import { DEFAULT_LANGUAGE, LANGUAGE_CODES } from "../i18n/languages";
import { safeHttpUrl } from "../links/safeUrl";
import { ConfirmRemoval } from "./ConfirmRemoval";
import { RepoFactLines } from "./RepoFactLines";

interface Props {
  sources: SourceSummary[];
  onDeleted(id: string): void;
}

export function SourceList({ sources, onDeleted }: Props) {
  const { t, i18n } = useTranslation();
  const [confirming, setConfirming] = useState<string | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const language =
    LANGUAGE_CODES.find((code) => code === i18n.resolvedLanguage) ?? DEFAULT_LANGUAGE;

  async function remove(id: string) {
    setFailure(null);
    try {
      await deleteSource(id);
      onDeleted(id);
    } catch (error) {
      setFailure(errorKey(error));
    }
    setConfirming(null);
  }

  // The next import brings a repo of the user's own back.
  const question = (source: SourceSummary) =>
    t(source.repo?.owned ? "sources.list.confirm_delete_own_repo" : "sources.list.confirm_delete");

  if (sources.length === 0) return <p className="empty-state">{t("sources.list.empty")}</p>;

  return (
    <>
      <ul className="entries">
        {sources.map((source) => (
          <li key={source.id} className="entry">
            <div>
              {source.url ? (
                <a href={safeHttpUrl(source.url)} target="_blank" rel="noreferrer" dir="ltr">
                  {source.title}
                </a>
              ) : (
                <strong dir="auto">{source.title}</strong>
              )}
              <div className="dates">
                {t(`sources.kind.${source.kind}`)}
                {source.language && ` · ${t(`sources.language.${source.language}`)}`}
                {source.link_status && source.link_status !== "none" &&
                  ` · ${t(`sources.link_status.${source.link_status}`)}`}
                {" · "}
                {formatDate(new Date(source.created_at), language, { dateStyle: "medium" })}
              </div>
              {source.repo && <RepoFactLines facts={source.repo} />}
              {source.kind === "github_repo" && confirming === source.id && (
                <ConfirmRemoval
                  question={question(source)}
                  yes={t("profile.delete_yes")}
                  onConfirm={() => void remove(source.id)}
                  onCancel={() => setConfirming(null)}
                />
              )}
            </div>
            {confirming !== source.id ? (
              <div className="buttons">
                <button
                  type="button"
                  aria-label={t("profile.delete_named", { name: source.title })}
                  onClick={() => setConfirming(source.id)}
                >
                  {t("profile.delete")}
                </button>
              </div>
            ) : source.kind === "github_repo" ? null : (
              <div className="buttons" role="group" aria-label={t("sources.list.confirm_delete")}>
                <span>{t("sources.list.confirm_delete")}</span>
                <button className="danger" type="button" onClick={() => void remove(source.id)}>
                  {t("profile.delete_yes")}
                </button>
                <button type="button" onClick={() => setConfirming(null)}>
                  {t("profile.cancel")}
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {failure && (
        <p className="form-error" role="alert">
          {t(failure)}
        </p>
      )}
    </>
  );
}
