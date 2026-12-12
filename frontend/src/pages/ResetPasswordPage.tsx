/**
 * Choosing a new password from the emailed link (/reset-password?token=…; M13.9). The
 * link works once and for 30 minutes; a used or expired one says so and offers a new one.
 */
import { type FormEvent, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { resetPassword } from "../api/auth";
import { type ErrorKey, errorKey } from "../api/errors";

const MIN_PASSWORD = 8;

export function ResetPasswordPage() {
  const { t } = useTranslation();
  const id = useId();
  const [params] = useSearchParams();
  const [password, setPassword] = useState("");
  const [done, setDone] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | "auth.validation.password_too_short" | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (password.length < MIN_PASSWORD) {
      setFailure("auth.validation.password_too_short");
      return;
    }
    setFailure(null);
    try {
      await resetPassword(params.get("token") ?? "", password);
      setDone(true);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <main className="auth-page">
      <h1>{t("account_email.forgot_title")}</h1>
      {done ? (
        <p className="alert alert-success" role="status">{t("account_email.password_saved")}</p>
      ) : (
        <form className="stack" onSubmit={(event) => void submit(event)}>
          <div className="field">
            <label className="required" htmlFor={`${id}-password`}>{t("account_email.new_password")}</label>
            <input id={`${id}-password`} type="password" dir="ltr" required autoComplete="new-password"
              value={password} onChange={(event) => setPassword(event.target.value)} />
          </div>
          {failure && <p className="form-error" role="alert">{t(failure)}</p>}
          {failure === "errors.invalid_or_expired_link" && (
            <p><Link to="/forgot-password">{t("account_email.forgot")}</Link></p>
          )}
          <div className="buttons">
            <button className="primary" type="submit">{t("account_email.save_password")}</button>
          </div>
        </form>
      )}
      <p>
        <Link to="/login">{t("account_email.to_login")}</Link>
      </p>
    </main>
  );
}
