/**
 * The student's switch for showing their self-test attempts to organizations that check
 * their skills (M11.12, D-040; `GET`/`PUT /profile/attempts-sharing`). Off by default;
 * saved as soon as it's changed.
 */
import { useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { getAttemptsSharing, setAttemptsSharing } from "../api/profile";

export function AttemptsSharing() {
  const { t } = useTranslation();
  const id = useId();
  const [on, setOn] = useState<boolean | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    getAttemptsSharing()
      .then((s) => setOn(s.consented_at !== null))
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  async function change(next: boolean) {
    setFailure(null);
    try {
      setOn((await setAttemptsSharing(next)).consented_at !== null);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <section className="card stack" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{t("attempts_sharing.title")}</h2>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={on === true}
          disabled={on === null}
          aria-describedby={`${id}-hint`}
          onChange={(event) => void change(event.target.checked)}
        />
        {t("attempts_sharing.label")}
      </label>
      <p className="hint" id={`${id}-hint`}>{t("attempts_sharing.hint")}</p>
      {failure && <p className="form-error" role="alert">{t(failure)}</p>}
    </section>
  );
}
