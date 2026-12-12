/**
 * "Please confirm your email" (M13.9), on the dashboard while the address isn't confirmed,
 * with a button to send the link again.
 */
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { sendVerification } from "../api/auth";
import { type ErrorKey, errorKey } from "../api/errors";
import { useAuth } from "../auth/context";

export function EmailNotice() {
  const { t } = useTranslation();
  const auth = useAuth();
  const [result, setResult] = useState<"sent" | ErrorKey | null>(null);
  if (auth.state.status !== "logged-in" || auth.state.user.email_verified) return null;

  async function again() {
    try {
      await sendVerification();
      setResult("sent");
    } catch (error) {
      setResult(errorKey(error));
    }
  }

  return (
    <div className="alert alert-info">
      <p>{t("account_email.unverified")}</p>
      <button type="button" onClick={() => void again()}>{t("account_email.send_again")}</button>
      {result === "sent" && <p role="status">{t("account_email.sent_again")}</p>}
      {result && result !== "sent" && <p role="alert">{t(result)}</p>}
    </div>
  );
}
