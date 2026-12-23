/**
 * Compare candidates (/organizations/:orgId/compare?posting=…&codes=A,B; members of a
 * verified employer; M14.6, docs/design/sharing.md §2): 2–5 candidates against one
 * posting, side by side in the order picked, never ranked. Each shows the rules' match
 * category, whether the level fits, the Matching Agent's text in the interface language
 * (or, when it failed a guardrail, the rules' summary), and the skills by group, saying which ones only the
 * candidate describes (D-051). Up to 5
 * AI calls: it can take a minute, so the page says so while it waits.
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams, useSearchParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import type { Group } from "../api/matches";
import {
  type ComparedCandidate,
  type ComparedSkill,
  type Comparison,
  compareCandidates,
} from "../api/recruiting";
import { useInterfaceLanguage, useSkillNames } from "../i18n/skillNames";
import en from "../locales/en.json";
import { shownStatus } from "../skills/shownStatus";

const GROUPS: Group[] = ["matched", "covered_by_alternative", "to_strengthen", "missing"];
type Summary = "summary_strong" | "summary_partial" | "summary_weak" | "summary_no_required";

export function ComparePage() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const { orgId = "" } = useParams();
  const [params] = useSearchParams();
  const posting = params.get("posting") ?? "";
  const codes = params.get("codes") ?? "";
  /** The latest answer or error, with what it answers (a new request shows the wait). */
  const [answer, setAnswer] = useState<
    { key: string; result: Comparison | null; failure: ErrorKey | null } | null
  >(null);
  const key = [orgId, posting, codes, language].join("|");
  const current = answer?.key === key ? answer : null;
  const result = current?.result ?? null;
  const failure = current?.failure ?? null;

  useEffect(() => {
    compareCandidates(orgId, posting, codes.split(",").filter(Boolean), language)
      .then((r) => setAnswer({ key, result: r, failure: null }))
      .catch((error: unknown) => setAnswer({ key, result: null, failure: errorKey(error) }));
  }, [key, orgId, posting, codes, language]);

  return (
    <main className="profile-page">
      <p>
        <Link to={`/organizations/${encodeURIComponent(orgId)}/candidates`}>
          {t("recruiting.back")}
        </Link>
      </p>
      <h1>{t("recruiting.compare_title")}</h1>
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {!result && !failure && <p className="loading" role="status">{t("recruiting.comparing")}</p>}
      {result && (
        <>
          <p>{t("recruiting.compare_for", { title: result.posting.title })}</p>
          <p className="hint">{t("recruiting.compare_note")}</p>
          <ul className="entries">
            {result.candidates.map((c) => (
              <Compared key={c.code} orgId={orgId} candidate={c} />
            ))}
          </ul>
        </>
      )}
    </main>
  );
}

function Compared({ orgId, candidate: c }: { orgId: string; candidate: ComparedCandidate }) {
  const { t } = useTranslation();
  const { name, join } = useSkillNames();
  const label = (s: ComparedSkill) =>
    s.status && shownStatus({ status: s.status, self_described: s.self_described }) === "self_described"
      ? t("recruiting.skill_self_described", { skill: name(s) })
      : name(s);
  const summary = c.rules_explanation.find((item) =>
    Object.hasOwn(en.matches.explanation, item.code) && item.code.startsWith("summary_"));
  return (
    <li className="card stack">
      <h2>
        <Link
          to={`/organizations/${encodeURIComponent(orgId)}/candidates/${encodeURIComponent(c.code)}`}
        >
          {t("recruiting.code", { code: c.code })}
        </Link>
      </h2>
      <p>
        <span className={`match-category match-${c.category}`}>
          {t(`matches.category.${c.category}`)}
        </span>
      </p>
      {c.level_fits && <p>{t(`recruiting.level_fits.${c.level_fits}`)}</p>}
      {c.explained_by === "agent" ? (
        <div className="stack" dir="auto">
          {c.headline && <strong>{c.headline}</strong>}
          {c.explanation && <p>{c.explanation}</p>}
          {c.next_step && <p>{t("recruiting.next_step", { text: c.next_step })}</p>}
        </div>
      ) : (
        <>
          <p className="hint">{t("recruiting.by_rules")}</p>
          {summary && <p>{t(`matches.explanation.${summary.code as Summary}`, summary.data)}</p>}
        </>
      )}
      <dl>
        {GROUPS.filter((g) => c[g].length > 0).map((g) => (
          <div key={g}>
            <dt>{t(`matches.group.${g}`)}</dt>
            <dd>{join(c[g].map(label))}</dd>
          </div>
        ))}
      </dl>
    </li>
  );
}
