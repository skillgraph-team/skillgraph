/**
 * How many of a posting's required skills the profile covers ("4 of 5"), or that the
 * posting doesn't say which skills are required.
 */
import { useTranslation } from "react-i18next";

import type { MatchSummary } from "../api/matches";

export function RequiredSkills({ match }: { match: MatchSummary }) {
  const { t } = useTranslation();
  if (match.required_total === 0) return <span>{t("matches.no_required")}</span>;
  return (
    <span>
      {t("matches.required_covered", {
        matched: match.required_matched,
        total: match.required_total,
      })}
    </span>
  );
}
