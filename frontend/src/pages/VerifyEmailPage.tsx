/**
 * Confirming an email address from the emailed link (/verify-email?token=…; M13.9). Works
 * logged in or out; it confirms once and says so, or says the link is used or expired.
 */
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { verifyEmail } from "../api/auth";
import { type ErrorKey, errorKey } from "../api/errors";
import { useAuth } from "../auth/context";

export function VerifyEmailPage() {
  const { t } = useTranslation();
  const auth = useAuth();
  const [params] = useSearchParams();
  const [state, setState] = useState<"working" | "done" | ErrorKey>("working");
  const sent = useRef(false);

  useEffect(() => {
    if (sent.current) return; // a token works once: never send it twice
    sent.current = true;
    verifyEmail(params.get("token") ?? "")
      .then(() => {
        setState("done");
        // The address is confirmed either way; a failed refresh only delays the banner.
        auth.refresh().catch((error: unknown) => console.error("Couldn't refresh the login", error));
      })
      .catch((error: unknown) => setState(errorKey(error)));
  }, [params, auth]);

  return (
    <main className="auth-page">
      <h1>{t("account_email.verify_title")}</h1>
      {state === "working" && <p className="loading" role="status">{t("account_email.verifying")}</p>}
      {state === "done" && <p className="alert alert-success" role="status">{t("account_email.verified")}</p>}
      {state !== "working" && state !== "done" && <p className="alert alert-error" role="alert">{t(state)}</p>}
      <p>
        <Link to="/">{t("nav.home")}</Link>
      </p>
    </main>
  );
}
