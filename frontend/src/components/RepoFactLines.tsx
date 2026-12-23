/**
 * What the source list says about one repo (M18.4): whose it is, how many of its commits
 * and code files are the user's, and which AI tools the user's commits credit. The AI
 * credit is information only (D-048), so it looks like the rest. Unknown facts are left out.
 */
import { useTranslation } from "react-i18next";

import type { RepoFacts } from "../api/sources";
import { DEFAULT_LANGUAGE } from "../i18n/languages";

export function RepoFactLines({ facts }: { facts: RepoFacts }) {
  const { t, i18n } = useTranslation();
  const { commits, ai_credit: credit } = facts;

  const about: string[] = [];
  if (facts.owned) about.push(t("sources.repo.own"));
  else if (facts.added_by_user) about.push(t("sources.repo.team"));
  if (facts.is_fork) about.push(t("sources.repo.fork"));
  else {
    if (commits)
      about.push(t("sources.repo.commits", { mine: commits.by_user, total: commits.total }));
    about.push(
      facts.code_files === null
        ? t("sources.repo.code_not_read")
        : t("sources.repo.code_files", {
            total: facts.code_files,
            mine: facts.code_files_by_user ?? 0,
          }),
    );
  }
  const list = new Intl.ListFormat(i18n.resolvedLanguage ?? DEFAULT_LANGUAGE, { type: "unit" });

  return (
    <>
      <div className="dates">{about.join(" · ")}</div>
      {!facts.is_fork && credit && credit.commits_credited > 0 && (
        <div className="dates">
          {t("sources.repo.ai_credit", {
            credited: credit.commits_credited,
            checked: credit.commits_checked,
            tools: list.format(credit.tools),
          })}
        </div>
      )}
    </>
  );
}
