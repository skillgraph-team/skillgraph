/**
 * Opportunities screen (/matches, logged-in users only): every posting the user was
 * matched against, strongest first. Each shows its category word (never a percentage,
 * docs/design/match-explanations.md), how many required skills the profile covers, the
 * AI agents' headline when they explained it, the top matched skills and the top gaps,
 * and opens the detail (/matches/:opportunityId). "Match me with the postings" matches
 * the user against every posting with the fixed rules (POST /matches). A link opens the
 * search (/opportunities/search, M13.7). A label says when a match rests only on what
 * the student describes (`self_described_only`, M18.5). Above the postings, the roles the
 * user most likely fits (components/LikelyRoles.tsx, M21.1).
 *
 * The headline is written in the language of its run, so it gets `lang` and `dir="auto"`.
 */
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import { listMatches, type MatchSummary, matchWithRules } from "../api/matches";
import { LikelyRoles } from "../components/LikelyRoles";
import { RequiredSkills } from "../components/RequiredSkills";
import { useSkillList } from "../i18n/skillNames";

function MatchCard({ match }: { match: MatchSummary }) {
  const { t } = useTranslation();
  const list = useSkillList();
  const o = match.opportunity;
  return (
    <li className="entry match-card">
      <Link to={`/matches/${encodeURIComponent(o.id)}`}>
        <bdi>{o.title}</bdi>
      </Link>
      <span className="dates">
        <bdi>{o.organization}</bdi>
        {o.location && (
          <>
            {" · "}
            <bdi>{o.location}</bdi>
          </>
        )}
      </span>
      <span className={`match-category match-${match.category}`}>
        {t(`matches.category.${match.category}`)}
      </span>
      {match.self_described_only && <span className="badge">{t("matches.self_described_only")}</span>}
      {match.posting_closed && <span className="badge">{t("matches.closed")}</span>}
      <RequiredSkills match={match} />
      {match.headline && (
        <span lang={match.language} dir="auto">
          {match.headline}
        </span>
      )}
      {match.top_matched.length > 0 && (
        <span>
          {t("matches.top_matched", { skills: list(match.top_matched) })}
        </span>
      )}
      {match.top_gaps.length > 0 && (
        <span>{t("matches.top_gaps", { skills: list(match.top_gaps) })}</span>
      )}
    </li>
  );
}

export function MatchesPage() {
  const { t } = useTranslation();
  const [matches, setMatches] = useState<MatchSummary[] | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [matching, setMatching] = useState(false);

  const load = useCallback((loading: Promise<MatchSummary[]>) => {
    loading
      .then((loaded) => {
        setMatches(loaded);
        setFailure(null);
      })
      .catch((error: unknown) => setFailure(errorKey(error)))
      .finally(() => setMatching(false));
  }, []);

  useEffect(() => load(listMatches()), [load]);

  function match() {
    setMatching(true);
    load(matchWithRules());
  }

  return (
    <main className="profile-page">
      <h1>{t("matches.title")}</h1>
      <p>
        <Link to="/opportunities/search">{t("search.open")}</Link>
      </p>
      <p>{t("matches.intro")}</p>
      <div className="buttons">
        <button className="primary" type="button" disabled={matching} onClick={match}>
          {t("matches.match")}
        </button>
        {matching && <span className="loading" role="status">{t("matches.matching")}</span>}
      </div>
      {failure && (
        <p className="alert alert-error" role="alert">
          {t(failure)}
        </p>
      )}
      <LikelyRoles refresh={matches} />
      {!matches && !failure && <p className="loading" role="status">{t("matches.loading")}</p>}
      {matches && matches.length === 0 && <p className="empty-state">{t("matches.empty")}</p>}
      {matches && matches.length > 0 && (
        <ul className="entries" aria-label={t("matches.title")}>
          {matches.map((m) => (
            <MatchCard key={m.opportunity.id} match={m} />
          ))}
        </ul>
      )}
    </main>
  );
}
