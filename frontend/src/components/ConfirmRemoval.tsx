/**
 * The question before GitHub data is removed (M18.4): a repo, everything (withdrawing
 * consent), or the repos of another username. It always says what goes along: the texts the
 * AI agents wrote, which may quote the repos (backend/app/services/run_privacy.py).
 */
import { useTranslation } from "react-i18next";

interface Props {
  question: string;
  /** The text of the button that goes ahead. */
  yes: string;
  onConfirm(): void;
  onCancel(): void;
}

export function ConfirmRemoval({ question, yes, onConfirm, onCancel }: Props) {
  const { t } = useTranslation();
  return (
    <div className="stack" role="group" aria-label={question}>
      <p>{question}</p>
      <p className="hint">{t("sources.github.also_cleared")}</p>
      <div className="buttons">
        <button className="danger" type="button" onClick={onConfirm}>
          {yes}
        </button>
        <button type="button" onClick={onCancel}>
          {t("profile.cancel")}
        </button>
      </div>
    </div>
  );
}
