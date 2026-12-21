/**
 * The weekly digest's unsubscribe link (/unsubscribe?token=…; M13.11): turns the digest
 * off without logging in, once, and says so.
 */
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { unsubscribe } from "../api/notifications";
import { useSearchParams } from "react-router";

export function UnsubscribePage() {
  const { t } = useTranslation();
  const [params] = useSearchParams();
  const [state, setState] = useState<"working" | "done" | ErrorKey>("working");
  const sent = useRef(false);

  useEffect(() => {
    if (sent.current) return;
    sent.current = true;
    unsubscribe(params.get("token") ?? "")
      .then(() => setState("done"))
      .catch((error: unknown) => setState(errorKey(error)));
  }, [params]);

  return (
    <main className="auth-page">
      <h1>{t("notifications.unsubscribe_title")}</h1>
      {state === "working" && <p className="loading" role="status">{t("notifications.unsubscribe_working")}</p>}
      {state === "done" && <p className="alert alert-success" role="status">{t("notifications.unsubscribed")}</p>}
      {state !== "working" && state !== "done" && <p className="alert alert-error" role="alert">{t(state)}</p>}
    </main>
  );
}
