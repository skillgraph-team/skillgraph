/**
 * A list of profile changes (M12.8, from M12.7's history): for each, the skill, what
 * happened (added as / removed / moved from → to), why (a new source, the weekly update,
 * an assessment, a correction, a rebuild) and when. Used by the dashboard's "Recent profile
 * updates" and by the history page. A change keeps only the status of that moment, so it can't
 * say "described on your CV" (D-050): a sentence under the list says so.
 */
import { useTranslation } from "react-i18next";

import type { ProfileChange } from "../api/history";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage, useSkillNames } from "../i18n/skillNames";

function useStateText() {
  const { t } = useTranslation();
  return (status: string | null, confidence: string | null) =>
    status && confidence
      ? t("history.state", {
          status: t(`skills.status.${status as "claimed"}`),
          confidence: t(`skills.confidence.${confidence as "low"}`),
        })
      : "";
}

export function ProfileChanges({ changes }: { changes: ProfileChange[] }) {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const { name } = useSkillNames();
  const state = useStateText();

  return (
    <>
      <ul className="entries">
        {changes.map((c) => (
          <li key={c.id} className="entry">
            <div>
              <strong>
                <bdi>{name(c)}</bdi>
              </strong>{" "}
              {c.change === "added" &&
                t("history.added", {
                  state: state(c.status_after, c.confidence_after),
                })}
              {c.change === "removed" && t("history.removed")}
              {c.change === "changed" &&
                t(
                  c.status_move === "down" ||
                    (!c.status_move && c.confidence_move === "down")
                    ? "history.went_down"
                    : "history.went_up",
                  {
                    from: state(c.status_before, c.confidence_before),
                    to: state(c.status_after, c.confidence_after),
                  },
                )}
              <div className="dates">
                {t(`history.cause.${c.cause}`)} ·{" "}
                {formatDate(new Date(c.created_at), language, {
                  dateStyle: "medium",
                })}
              </div>
            </div>
          </li>
        ))}
      </ul>
      <p className="hint">{t("history.status_note")}</p>
    </>
  );
}
