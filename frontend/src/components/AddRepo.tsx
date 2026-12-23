/**
 * Adds one repo by its name or github.com address (M18.4, `POST /sources/github/repo`):
 * mostly a team repo on someone else's account. GitHubConnect shows it once a username has
 * been imported, since the backend needs it to tell which commits are the user's.
 */
import { type FormEvent, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { addGitHubRepo } from "../api/sources";

interface Props {
  /** Called after a repo was added. */
  onAdded(): void;
}

export function AddRepo({ onAdded }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [added, setAdded] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setAdded(null);
    const repo = name.trim();
    if (!repo) return setFailure("errors.github_repo_name_invalid");
    setFailure(null);
    setBusy(true);
    try {
      const source = await addGitHubRepo(repo);
      setAdded(source.title);
      setName("");
      onAdded();
    } catch (error) {
      setFailure(errorKey(error));
    }
    setBusy(false);
  }

  return (
    <form className="entry-form" noValidate onSubmit={(event) => void submit(event)}>
      <div className="field">
        <label htmlFor={`${id}-repo`}>{t("sources.github.add_repo.label")}</label>
        <input
          id={`${id}-repo`}
          aria-describedby={`${id}-hint`}
          dir="ltr"
          autoComplete="off"
          spellCheck={false}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <p className="hint" id={`${id}-hint`}>
          {t("sources.github.add_repo.hint")}
        </p>
      </div>
      {busy && <p className="loading" role="status">{t("sources.github.importing")}</p>}
      {failure && <p className="form-error" role="alert">{t(failure)}</p>}
      {added && (
        <p className="alert alert-success" role="status">
          {t("sources.github.add_repo.added", { name: added })}
        </p>
      )}
      <div className="buttons">
        <button type="submit" disabled={busy}>
          {t("sources.github.add_repo.add")}
        </button>
      </div>
    </form>
  );
}
