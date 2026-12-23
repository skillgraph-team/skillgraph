/**
 * The label a skill gets on the student's screens (D-050, evidence model section 11).
 * `shownStatus(skill)` is the skill's status, except that a `demonstrated` skill nothing
 * but the CV supports is shown as `described_on_cv`. Display only: the status itself, the
 * matches and what employers see don't change. Every student screen asks here; the texts
 * are `skills.status.*` and `skills.group.*`, the badge is `badge-<shown status>`.
 */
import type { Skill, Status } from "../api/skills";

export type ShownStatus = Status | "described_on_cv";

/** Strongest first, the order of every list grouped by status. */
export const SHOWN_STATUSES: ShownStatus[] = [
  "assessed",
  "demonstrated",
  "described_on_cv",
  "claimed",
  "unverified",
];

export function shownStatus(
  skill: Pick<Skill, "status" | "supported_by_cv_only">,
): ShownStatus {
  return skill.status === "demonstrated" && skill.supported_by_cv_only
    ? "described_on_cv"
    : skill.status;
}
