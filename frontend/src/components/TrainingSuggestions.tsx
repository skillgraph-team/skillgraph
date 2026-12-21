/**
 * Training suggestions for the shown group (M15.5, from M15.4). Generated on request (an
 * AI call), for the chosen postings. Each shows the AI's suggestion and why, when they
 * passed the figure check; otherwise "figures only", with the figures and resources.
 * The AI's text is written in the language asked for; resource titles keep theirs.
 */
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { type ErrorKey, errorKey } from "../api/errors";
import { suggestTraining, type Training } from "../api/institutions";
import { useInterfaceLanguage } from "../i18n/skillNames";
import { safeHttpUrl } from "../links/safeUrl";

interface Props {
  orgId: string;
  cohortId: string | null;
  postingIds: string[];
}

export function TrainingSuggestions({ orgId, cohortId, postingIds }: Props) {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const [training, setTraining] = useState<Training | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const tooFew = t("institution_dashboard.too_few");

  async function suggest() {
    setBusy(true);
    setFailure(null);
    try {
      setTraining(await suggestTraining(orgId, cohortId, postingIds, language));
    } catch (error) {
      setFailure(errorKey(error));
    }
    setBusy(false);
  }

  return (
    <section className="card stack" aria-labelledby="training-title">
      <h2 id="training-title">{t("institution_dashboard.training_title")}</h2>
      <p>{t("institution_dashboard.training_intro")}</p>
      {postingIds.length === 0 ? (
        <p className="hint">{t("institution_dashboard.training_needs_postings")}</p>
      ) : (
        <div className="buttons no-print">
          <button className="primary" type="button" disabled={busy} onClick={() => void suggest()}>
            {t("institution_dashboard.suggest")}
          </button>
          {busy && <span className="loading" role="status">{t("institution_dashboard.suggesting")}</span>}
        </div>
      )}
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {training && (
        <ol className="entries">
          {training.suggestions.map((s) => (
            <li key={s.skill_id} className="entry">
              <strong>{s.figures.name}</strong>
              {s.written_by === "agent" ? (
                <>
                  <span dir="auto">{s.suggestion}</span>
                  <span dir="auto" className="hint">{s.why}</span>
                </>
              ) : (
                <span className="hint">{t("institution_dashboard.figures_only")}</span>
              )}
              <span>
                {t("institution_dashboard.figures_line", {
                  missing: s.figures.missing ?? tooFew,
                  to_strengthen: s.figures.to_strengthen ?? tooFew,
                  postings: s.figures.postings_asking,
                })}
              </span>
              {s.resources.length > 0 && (
                <ul>
                  {s.resources.map((r) => (
                    <li key={r.id}>
                      <a href={safeHttpUrl(r.url)} target="_blank" rel="noreferrer" lang={r.language}>
                        <bdi>{r.title}</bdi>
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
