/**
 * A candidate's skills as a recruiter sees them (M14.6, docs/design/sharing.md §2): name,
 * status badge ("described by the candidate" when nothing else supports a demonstrated skill,
 * D-051) and confidence; with `withEvidence`, each skill's evidence summaries
 * (kind, month, reason; worded about "the candidate"), present only when the candidate
 * shares `skills_with_evidence`. Never a quote.
 */
import { useTranslation } from "react-i18next";

import type { CandidateSkill, EvidenceSummary } from "../api/recruiting";
import { formatDate } from "../i18n/format";
import { useInterfaceLanguage, useSkillNames } from "../i18n/skillNames";
import en from "../locales/en.json";
import { shownStatus } from "../skills/shownStatus";

type Kind = keyof typeof en.recruiting.kind;
type Reason = keyof typeof en.evidence.reason;

function EvidenceLine({ item }: { item: EvidenceSummary }) {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const kind: Kind = Object.hasOwn(en.recruiting.kind, item.kind) ? (item.kind as Kind) : "cv";
  const reason: Reason = Object.hasOwn(en.evidence.reason, item.reason_code)
    ? (item.reason_code as Reason)
    : "not_judged";
  const month = formatDate(new Date(`${item.month}-01T00:00:00Z`), language, {
    year: "numeric",
    month: "long",
    timeZone: "UTC",
  });
  // The student-side texts that say "you" have a recruiter version (the candidate's …).
  const reasonText = Object.hasOwn(en.recruiting.reason, reason)
    ? t(`recruiting.reason.${reason as keyof typeof en.recruiting.reason}`)
    : t(`evidence.reason.${reason}`);
  return (
    <li>
      {t("recruiting.evidence_line", {
        kind: t(`recruiting.kind.${kind}`),
        month,
        reason: reasonText,
      })}
    </li>
  );
}

function StatusBadge({ skill }: { skill: CandidateSkill }) {
  const { t } = useTranslation();
  const status = shownStatus(skill);
  return (
    <span className={`badge badge-${status}`}>
      {status === "self_described" ? t("recruiting.self_described") : t(`skills.status.${status}`)}
    </span>
  );
}

export function CandidateSkills({
  skills,
  withEvidence = false,
}: {
  skills: CandidateSkill[];
  withEvidence?: boolean;
}) {
  const { t } = useTranslation();
  const { name } = useSkillNames();
  return (
    <ul className="entries">
      {skills.map((s) => (
        <li key={s.skill_id} className="entry">
          <strong>{name(s)}</strong>
          <span>
            <StatusBadge skill={s} />{" "}
            {t("recruiting.confidence", { level: t(`skills.confidence.${s.confidence}`) })}
          </span>
          {withEvidence && s.evidence.length > 0 && (
            <ul>
              {s.evidence.map((item, i) => (
                <EvidenceLine key={`${item.kind}-${item.month}-${String(i)}`} item={item} />
              ))}
            </ul>
          )}
        </li>
      ))}
    </ul>
  );
}
