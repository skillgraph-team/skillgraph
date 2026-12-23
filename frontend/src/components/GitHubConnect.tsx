/**
 * Connecting GitHub (D-009: a public username, no GitHub login).
 *
 * 1. Without consent: the consent text (what is read, that it's public data only, how to
 *    take it back) and an **Allow** button (`PUT /profile/github-consent`). A user who agreed
 *    to an older text (no consent, but a username) is told what's new, and can still withdraw.
 * 2. With consent: a username field and **Import** (`POST /sources/github`), which asks to
 *    confirm when another username would replace the imported one, and
 *    **Withdraw consent**, which asks to confirm because it deletes every imported repo.
 * 3. After an import: a second form to add a team repo by name (AddRepo.tsx, M18.4).
 */
import { type FormEvent, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  type GitHubConsent,
  getGitHubConsent,
  giveGitHubConsent,
  importGitHub,
  withdrawGitHubConsent,
} from "../api/sources";
import { AddRepo } from "./AddRepo";
import { ConfirmRemoval } from "./ConfirmRemoval";

// GitHub's rule, as in backend/app/api/github.py: letters, digits, single hyphens inside.
const USERNAME = /^[A-Za-z0-9](?:-?[A-Za-z0-9])*$/;

type Result = ErrorKey | "sources.github.username_invalid" | { imported: number } | null;

interface Props {
  /** Called after anything that changes the list of sources. */
  onChanged(): void;
}

export function GitHubConnect({ onChanged }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const [consent, setConsent] = useState<GitHubConsent | null>(null);
  const [username, setUsername] = useState("");
  const [result, setResult] = useState<Result>(null);
  const [busy, setBusy] = useState(false);
  // The question on screen: withdraw, or replace the imported username with this one.
  const [asking, setAsking] = useState<"withdraw" | { replaceWith: string } | null>(null);

  useEffect(() => {
    let active = true;
    getGitHubConsent()
      .then((loaded) => {
        if (!active) return;
        setConsent(loaded);
        setUsername(loaded.github_username ?? "");
      })
      .catch((error: unknown) => active && setResult(errorKey(error)));
    return () => {
      active = false;
    };
  }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setResult(null);
    try {
      await action();
    } catch (error) {
      setResult(errorKey(error));
    }
    setBusy(false);
  }

  const allow = () => run(async () => setConsent(await giveGitHubConsent()));

  const withdraw = () =>
    run(async () => {
      setAsking(null);
      await withdrawGitHubConsent();
      setConsent({ consented_at: null, github_username: null });
      setUsername("");
      onChanged();
    });

  function submit(event: FormEvent) {
    event.preventDefault();
    const name = username.trim();
    if (name.length > 39 || !USERNAME.test(name)) {
      return setResult("sources.github.username_invalid");
    }
    const imported = consent?.github_username;
    if (imported && imported.toLowerCase() !== name.toLowerCase()) {
      setResult(null);
      return setAsking({ replaceWith: name });
    }
    importRepos(name);
  }

  function importRepos(name: string) {
    setAsking(null);
    void run(async () => {
      const repos = await importGitHub(name);
      setConsent((current) => current && { ...current, github_username: name });
      setResult({ imported: repos.length });
      onChanged();
    });
  }

  const message =
    result === null ? null : typeof result === "string" ? (
      <p className="form-error" role="alert">
        {t(result)}
      </p>
    ) : (
      <p className="alert alert-success" role="status">{t("sources.github.imported", { count: result.imported })}</p>
    );

  if (!consent) return message;

  const withdrawal =
    asking === "withdraw" ? (
      <ConfirmRemoval
        question={t("sources.github.confirm_withdraw")}
        yes={t("sources.github.withdraw_yes")}
        onConfirm={() => void withdraw()}
        onCancel={() => setAsking(null)}
      />
    ) : null;
  const withdrawButton = (
    <button type="button" disabled={busy} onClick={() => setAsking("withdraw")}>
      {t("sources.github.withdraw")}
    </button>
  );

  if (!consent.consented_at) {
    const renewal = consent.github_username !== null;
    return (
      <div className="entry-form">
        {renewal && <p className="alert alert-info">{t("sources.github.consent.changed")}</p>}
        <div className="consent">
          <p>{t("sources.github.consent.what")}</p>
          <p>{t("sources.github.consent.commits")}</p>
          <p>{t("sources.github.consent.ai")}</p>
          <p>{t("sources.github.consent.employers")}</p>
          <p>{t("sources.github.consent.public")}</p>
          <p>{t("sources.github.consent.withdraw")}</p>
        </div>
        {message}
        {withdrawal ?? (
          <div className="buttons">
            <button className="primary" type="button" disabled={busy} onClick={() => void allow()}>
              {t("sources.github.consent.allow")}
            </button>
            {renewal && withdrawButton}
          </div>
        )}
      </div>
    );
  }

  return (
    <>
      <form className="entry-form" noValidate onSubmit={submit}>
        <div className="field">
          <label htmlFor={`${id}-username`}>{t("sources.github.username")}</label>
          <input
            id={`${id}-username`}
            dir="ltr"
            autoComplete="off"
            spellCheck={false}
            maxLength={39}
            value={username}
            onChange={(event) => {
              setUsername(event.target.value);
              setAsking(null);
            }}
          />
        </div>
        {busy && <p className="loading" role="status">{t("sources.github.importing")}</p>}
        {message}
        {withdrawal ??
          (asking && asking !== "withdraw" ? (
            <ConfirmRemoval
              question={t("sources.github.confirm_username", {
                old: consent.github_username,
                new: asking.replaceWith,
              })}
              yes={t("sources.github.username_yes")}
              onConfirm={() => importRepos(asking.replaceWith)}
              onCancel={() => setAsking(null)}
            />
          ) : (
            <div className="buttons">
              <button className="primary" type="submit" disabled={busy}>
                {t("sources.github.import")}
              </button>
              {withdrawButton}
            </div>
          ))}
      </form>
      {consent.github_username && <AddRepo onAdded={onChanged} />}
    </>
  );
}
