/**
 * The student's visibility setting (M14.7, docs/design/sharing.md §2 and §8): off, skills
 * only, or skills and evidence, each explained in plain words. Choosing a level above
 * off needs the consent box ticked before Save; choosing off says what it cancels.
 * Someone who agreed to an older text is told it changed (M18.11); their level stays until
 * they tick the box and save.
 * Saved with `PUT /profile/sharing`; it applies at once on the employer side.
 */
import { useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  getSharing,
  SHARING_LEVELS,
  type SharingLevel,
  type SharingSetting,
  setSharing,
} from "../api/privacy";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

export function SharingSettings() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const id = useId();
  const [setting, setSetting] = useState<SharingSetting | null>(null);
  const [level, setLevel] = useState<SharingLevel>("hidden");
  const [consent, setConsent] = useState(false);
  const [saved, setSaved] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    getSharing()
      .then((s) => {
        setSetting(s);
        setLevel(s.level);
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, []);

  function choose(next: SharingLevel) {
    setLevel(next);
    setConsent(false);
    setSaved(false);
  }

  async function save() {
    setFailure(null);
    try {
      const next = await setSharing(level, consent);
      setSetting(next);
      setConsent(false);
      setSaved(true);
    } catch (error) {
      setFailure(errorKey(error));
    }
  }

  const needsConsent = level !== "hidden";
  return (
    <section className="card stack" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{t("sharing.title")}</h2>
      <p>{t("sharing.intro")}</p>
      {setting?.text_changed && (
        <p className="alert alert-info">{t("sharing.text_changed")}</p>
      )}
      <fieldset className="stack" disabled={setting === null}>
        <legend>{t("sharing.level_legend")}</legend>
        {SHARING_LEVELS.map((value) => (
          <label key={value} className="checkbox">
            <input
              type="radio"
              name={`${id}-level`}
              value={value}
              checked={level === value}
              onChange={() => choose(value)}
            />
            {t(`sharing.level.${value}`)}
          </label>
        ))}
      </fieldset>
      {needsConsent ? (
        <label className="checkbox">
          <input
            type="checkbox"
            checked={consent}
            onChange={(event) => setConsent(event.target.checked)}
          />
          {t("sharing.consent")}
        </label>
      ) : (
        <p className="hint">{t("sharing.off_effect")}</p>
      )}
      <div className="buttons">
        <button
          type="button"
          className="primary"
          disabled={setting === null || (needsConsent && !consent)}
          onClick={() => void save()}
        >
          {t("sharing.save")}
        </button>
      </div>
      {setting?.consented_at && (
        <p className="hint">
          {t("sharing.consented_on", {
            date: formatDate(new Date(setting.consented_at), language),
          })}
        </p>
      )}
      {saved && <p className="alert alert-success" role="status">{t("sharing.saved")}</p>}
      {failure && <p className="form-error" role="alert">{t(failure)}</p>}
    </section>
  );
}
