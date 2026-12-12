/**
 * "Forgot your password?" (/forgot-password; M13.9): the account's email, then always the
 * same message, so the page never tells whether an account exists. The email (in the
 * account's language) holds a one-time link to /reset-password, valid 30 minutes.
 */
import { type FormEvent, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { forgotPassword } from "../api/auth";
import { type ErrorKey, errorKey } from "../api/errors";

export function ForgotPasswordPage() {
  const { t } = useTranslation();
  const id = useId();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFailure(null);
    try {
      await forgotPassword(email.trim());
      setSent(true);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <main className="auth-page">
      <h1>{t("account_email.forgot_title")}</h1>
      {sent ? (
        <p className="alert alert-success" role="status">{t("account_email.sent")}</p>
      ) : (
        <form className="stack" onSubmit={(event) => void submit(event)}>
          <p>{t("account_email.forgot_intro")}</p>
          <div className="field">
            <label className="required" htmlFor={`${id}-email`}>{t("auth.email")}</label>
            <input id={`${id}-email`} type="email" dir="ltr" required autoComplete="email"
              value={email} onChange={(event) => setEmail(event.target.value)} />
          </div>
          {failure && <p className="form-error" role="alert">{t(failure)}</p>}
          <div className="buttons">
            <button className="primary" type="submit">{t("account_email.send_link")}</button>
          </div>
        </form>
      )}
      <p>
        <Link to="/login">{t("account_email.to_login")}</Link>
      </p>
    </main>
  );
}
