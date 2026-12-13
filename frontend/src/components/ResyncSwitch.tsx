/**
 * The weekly update switch (M12.8; backend M12.6, D-044): on, SkillGraph reads GitHub and
 * the portfolio again each week and rebuilds the profile; off, it doesn't. Saved at once.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { getResync, setResync } from "../api/sources";

export function ResyncSwitch() {
  const { t } = useTranslation();
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [saved, setSaved] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    getResync()
      .then((setting) => setEnabled(setting.enabled))
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  async function change(next: boolean) {
    setSaved(false);
    setFailure(null);
    try {
      setEnabled((await setResync(next)).enabled);
      setSaved(true);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  return (
    <div className="stack">
      {enabled !== null && (
        <label className="checkbox">
          <input
            type="checkbox"
            checked={enabled}
            onChange={(e) => void change(e.target.checked)}
          />
          {t("sources.resync.label")}
        </label>
      )}
      <p className="hint">{t("sources.resync.hint")}</p>
      {saved && <p role="status">{t("sources.resync.saved")}</p>}
      {failure && (
        <p className="form-error" role="alert">
          {t(failure)}
        </p>
      )}
    </div>
  );
}
