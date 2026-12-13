/**
 * Adding a portfolio website (M12.8; backend M12.4), like GitHub: first the consent text
 * (what is read: the site's public pages, a few at most, following its robots.txt; how to
 * take it back) and **Allow**; then an address field and **Import**, and **Withdraw
 * consent**, which asks to confirm because it deletes the imported portfolio.
 */
import { type FormEvent, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  getPortfolioConsent,
  givePortfolioConsent,
  importPortfolio,
  type PortfolioConsent,
  withdrawPortfolioConsent,
} from "../api/sources";

type Result = ErrorKey | "sources.portfolio.url_invalid" | "imported" | null;

function isWebAddress(text: string): boolean {
  try {
    const url = new URL(text);
    return url.protocol === "https:" || url.protocol === "http:";
  } catch {
    return false;
  }
}

export function PortfolioConnect({ onChanged }: { onChanged(): void }) {
  const { t } = useTranslation();
  const id = useId();
  const [consent, setConsent] = useState<PortfolioConsent | null>(null);
  const [url, setUrl] = useState("");
  const [result, setResult] = useState<Result>(null);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    getPortfolioConsent()
      .then(setConsent)
      .catch((error: unknown) => setResult(errorKey(error)));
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

  function submit(event: FormEvent) {
    event.preventDefault();
    const address = url.trim();
    if (!isWebAddress(address))
      return setResult("sources.portfolio.url_invalid");
    void run(async () => {
      await importPortfolio(address);
      setResult("imported");
      onChanged();
    });
  }

  const message =
    result === null ? null : result === "imported" ? (
      <p className="alert alert-success" role="status">
        {t("sources.portfolio.imported")}
      </p>
    ) : (
      <p className="form-error" role="alert">
        {t(result)}
      </p>
    );

  if (!consent) return message;

  if (!consent.consented_at) {
    return (
      <div className="entry-form">
        <div className="consent">
          <p>{t("sources.portfolio.consent.what")}</p>
          <p>{t("sources.portfolio.consent.withdraw")}</p>
        </div>
        {message}
        <div className="buttons">
          <button
            className="primary"
            type="button"
            disabled={busy}
            onClick={() =>
              void run(async () => setConsent(await givePortfolioConsent()))
            }
          >
            {t("sources.portfolio.consent.allow")}
          </button>
        </div>
      </div>
    );
  }

  return (
    <form className="entry-form" noValidate onSubmit={submit}>
      <div className="field">
        <label htmlFor={`${id}-url`}>{t("sources.portfolio.url")}</label>
        <input
          id={`${id}-url`}
          type="url"
          dir="ltr"
          autoComplete="url"
          spellCheck={false}
          placeholder="https://"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
        />
      </div>
      {busy && (
        <p className="loading" role="status">
          {t("sources.portfolio.importing")}
        </p>
      )}
      {message}
      <div className="buttons">
        <button className="primary" type="submit" disabled={busy}>
          {t("sources.portfolio.import")}
        </button>
        {confirming ? (
          <span
            className="buttons"
            role="group"
            aria-label={t("sources.portfolio.confirm_withdraw")}
          >
            <span>{t("sources.portfolio.confirm_withdraw")}</span>
            <button
              className="danger"
              type="button"
              onClick={() =>
                void run(async () => {
                  setConfirming(false);
                  await withdrawPortfolioConsent();
                  setConsent({ consented_at: null });
                  setUrl("");
                  onChanged();
                })
              }
            >
              {t("profile.delete_yes")}
            </button>
            <button type="button" onClick={() => setConfirming(false)}>
              {t("profile.cancel")}
            </button>
          </span>
        ) : (
          <button type="button" onClick={() => setConfirming(true)}>
            {t("sources.portfolio.withdraw")}
          </button>
        )}
      </div>
    </form>
  );
}
