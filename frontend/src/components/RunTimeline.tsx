/**
 * The timeline of an agent run: one table row per status change of each task, in order.
 * Time and tokens are shown on the row that ends an attempt (done, failed, will retry);
 * the other rows leave them empty. Task codes stay as they are, left to right.
 */
import { useTranslation } from "react-i18next";

import { codeKey } from "../api/errors";
import type { TimelineEntry } from "../api/runs";
import { formatNumber } from "../i18n/format";
import type { Language } from "../i18n/languages";
import { TableScroll } from "./TableScroll";

interface Props {
  entries: TimelineEntry[];
  language: Language;
  /** The run ended well: with no steps, no agent was needed (M18.8). */
  done?: boolean;
}

export function RunTimeline({ entries, language, done = false }: Props) {
  const { t } = useTranslation();
  const number = (value: number) => formatNumber(value, language);
  const seconds = (ms: number) =>
    formatNumber(ms / 1000, language, {
      style: "unit",
      unit: "second",
      unitDisplay: "narrow",
      maximumFractionDigits: 1,
    });

  if (entries.length === 0) {
    return (
      <p className="empty-state">
        {t(done ? "runs.timeline.not_needed" : "runs.timeline.empty")}
      </p>
    );
  }

  return (
    <TableScroll label={t("runs.timeline.title")}>
      <table className="run-timeline" aria-labelledby="section-timeline">
        <thead>
          <tr>
            <th scope="col">{t("runs.timeline.sequence")}</th>
            <th scope="col">{t("runs.timeline.agent")}</th>
            <th scope="col">{t("runs.timeline.task")}</th>
            <th scope="col">{t("runs.timeline.status")}</th>
            <th scope="col">{t("runs.timeline.attempt")}</th>
            <th scope="col">{t("runs.timeline.duration")}</th>
            <th scope="col">{t("runs.timeline.tokens")}</th>
            <th scope="col">{t("runs.timeline.error")}</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((entry) => {
            const endsAttempt = entry.duration_ms !== null;
            return (
              <tr key={entry.sequence} className={entry.status === "failed" ? "failed" : undefined}>
                <td>{number(entry.sequence)}</td>
                <td>{t(`runs.agent.${entry.recipient}`)}</td>
                <td>
                  <code dir="ltr">{entry.task}</code>
                </td>
                <td>{entry.status && t(`runs.message_status.${entry.status}`)}</td>
                <td>{number(entry.attempt)}</td>
                <td>{entry.duration_ms !== null && seconds(entry.duration_ms)}</td>
                <td>{endsAttempt && `${number(entry.tokens_in)} / ${number(entry.tokens_out)}`}</td>
                <td>{entry.error_code && t(codeKey(entry.error_code))}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </TableScroll>
  );
}
