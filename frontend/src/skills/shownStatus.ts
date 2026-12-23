/**
 * The label a skill gets (D-050, D-051, evidence model section 11). `shownStatus(skill)` is
 * the skill's status, except that a `demonstrated` skill that only the student's own words
 * support (the CV, or what they typed in the app) is shown as `self_described`. Display only:
 * the status itself and the matches don't change. Every student and recruiter screen asks
 * here; the badge is `badge-<shown status>`. The student reads "described by you"
 * (`skills.status.*`, `skills.group.*`), a recruiter "described by the candidate"
 * (`recruiting.self_described`). For a recruiter `self_described` is null when the candidate
 * hasn't agreed to share it: they then read the status.
 */
import type { Status } from "../api/skills";

export type ShownStatus = Status | "self_described";

/** Strongest first, the order of every list grouped by status. */
export const SHOWN_STATUSES: ShownStatus[] = [
  "assessed",
  "demonstrated",
  "self_described",
  "claimed",
  "unverified",
];

export function shownStatus(
  skill: { status: Status; self_described: boolean | null },
): ShownStatus {
  return skill.status === "demonstrated" && skill.self_described
    ? "self_described"
    : skill.status;
}
