/**
 * Find candidates (/organizations/:orgId/candidates, members of a verified employer;
 * M14.6, docs/design/sharing.md): pick skills from the skill list, and the lowest status
 * and confidence; the query is kept in the address (`?skill=…&min_status=…`), so going
 * back from a card shows the same results. Each result is a pseudonymous card (code,
 * sharing level, studies, skills) with a link to the full card and a box to add it to a
 * comparison: 2–5 candidates against one of the organization's approved postings.
 */
import { useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import type { SkillName } from "../api/matches";
import { listPostings, type Posting } from "../api/organizations";
import {
  type CandidateCard,
  CONFIDENCES,
  type Confidence,
  getSkillCatalog,
  searchCandidates,
  STATUSES,
  type Status,
  studiesText,
} from "../api/recruiting";
import { CandidateSkills } from "../components/CandidateSkills";
import { SkillPicker } from "../components/SkillPicker";
import { formatNumber } from "../i18n/format";
import { useInterfaceLanguage } from "../i18n/skillNames";

const MAX_SKILLS = 10;
const MAX_COMPARED = 5;

export function CandidateSearchPage() {
  const { t } = useTranslation();
  const language = useInterfaceLanguage();
  const id = useId();
  const navigate = useNavigate();
  const { orgId = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const asked = params.getAll("skill");
  const askedStatus = (params.get("min_status") ?? "claimed") as Status;
  const askedConfidence = (params.get("min_confidence") ?? "low") as Confidence;

  const [catalog, setCatalog] = useState<SkillName[]>([]);
  const [postings, setPostings] = useState<Posting[]>([]);
  const [skills, setSkills] = useState<string[]>(asked);
  const [minStatus, setMinStatus] = useState<Status>(askedStatus);
  const [minConfidence, setMinConfidence] = useState<Confidence>(askedConfidence);
  /** The latest answer, with the query it answers (so a new query shows "Searching…"). */
  const [found, setFound] = useState<{ query: string; cards: CandidateCard[] } | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [posting, setPosting] = useState("");
  const [failure, setFailure] = useState<ErrorKey | null>(null);

  useEffect(() => {
    getSkillCatalog()
      .then(setCatalog)
      .catch((error: unknown) => setFailure(errorKey(error)));
    listPostings(orgId)
      .then((all) => {
        const approved = all.filter((p) => p.status === "approved");
        setPostings(approved);
        setPosting(approved[0]?.id ?? "");
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [orgId]);

  const query = params.toString();
  const results = found?.query === query ? found.cards : null;
  useEffect(() => {
    const wanted = new URLSearchParams(query);
    if (wanted.getAll("skill").length === 0) return;
    searchCandidates(orgId, {
      skills: wanted.getAll("skill"),
      minStatus: (wanted.get("min_status") ?? "claimed") as Status,
      minConfidence: (wanted.get("min_confidence") ?? "low") as Confidence,
    })
      .then((cards) => {
        setFailure(null);
        setFound({ query, cards });
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [orgId, query]);

  function search() {
    const next = new URLSearchParams();
    for (const skill of skills) next.append("skill", skill);
    next.set("min_status", minStatus);
    next.set("min_confidence", minConfidence);
    setPicked([]);
    setFailure(null);
    setParams(next);
  }

  function togglePick(code: string, on: boolean) {
    setPicked((current) => (on ? [...current, code] : current.filter((c) => c !== code)));
  }

  function compare() {
    const next = new URLSearchParams({ posting, codes: picked.join(",") });
    void navigate(`/organizations/${encodeURIComponent(orgId)}/compare?${next.toString()}`);
  }

  const searching = asked.length > 0 && results === null && !failure;
  return (
    <main className="profile-page">
      <h1>{t("recruiting.search_title")}</h1>
      <p>{t("recruiting.search_intro")}</p>
      <p>
        <Link to={`/organizations/${encodeURIComponent(orgId)}/contacts`}>
          {t("recruiting.sent_link")}
        </Link>
      </p>
      <form
        className="card stack"
        onSubmit={(event) => {
          event.preventDefault();
          search();
        }}
      >
        <SkillPicker catalog={catalog} chosen={skills} max={MAX_SKILLS} onChange={setSkills} />
        <div className="field">
          <label htmlFor={`${id}-status`}>{t("recruiting.min_status")}</label>
          <select
            id={`${id}-status`}
            value={minStatus}
            aria-describedby={`${id}-status-hint`}
            onChange={(event) => setMinStatus(event.target.value as Status)}
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>{t(`skills.status.${s}`)}</option>
            ))}
          </select>
          <p id={`${id}-status-hint`} className="hint">{t("recruiting.min_status_hint")}</p>
        </div>
        <div className="field">
          <label htmlFor={`${id}-confidence`}>{t("recruiting.min_confidence")}</label>
          <select
            id={`${id}-confidence`}
            value={minConfidence}
            onChange={(event) => setMinConfidence(event.target.value as Confidence)}
          >
            {CONFIDENCES.map((c) => (
              <option key={c} value={c}>{t(`skills.confidence.${c}`)}</option>
            ))}
          </select>
        </div>
        <div className="buttons">
          <button type="submit" className="primary" disabled={skills.length === 0}>
            {t("recruiting.search")}
          </button>
        </div>
      </form>

      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {searching && <p className="loading" role="status">{t("recruiting.searching")}</p>}
      {results?.length === 0 && <p className="empty-state">{t("recruiting.no_results")}</p>}
      {results && results.length > 0 && (
        <>
          <p role="status">
            {t("recruiting.found", { count: formatNumber(results.length, language) })}
          </p>
          <section className="card stack" aria-labelledby={`${id}-compare`}>
            <h2 id={`${id}-compare`}>{t("recruiting.compare_title")}</h2>
            <p className="hint">{t("recruiting.compare_hint")}</p>
            {postings.length === 0 ? (
              <p className="empty-state">{t("recruiting.no_postings")}</p>
            ) : (
              <>
                <div className="field">
                  <label htmlFor={`${id}-posting`}>{t("recruiting.posting")}</label>
                  <select
                    id={`${id}-posting`}
                    value={posting}
                    onChange={(event) => setPosting(event.target.value)}
                  >
                    {postings.map((p) => (
                      <option key={p.id} value={p.id}>{p.title}</option>
                    ))}
                  </select>
                </div>
                <div className="buttons">
                  <button
                    type="button"
                    className="primary"
                    disabled={picked.length < 2 || !posting}
                    onClick={compare}
                  >
                    {t("recruiting.compare")}
                  </button>
                </div>
              </>
            )}
          </section>
          <ul className="entries">
            {results.map((c) => (
              <li key={c.code} className="card stack">
                <h2>{t("recruiting.code", { code: c.code })}</h2>
                <p>
                  {t(`recruiting.level.${c.level === "hidden" ? "skills" : c.level}`)}
                  {c.studies.length > 0 &&
                    ` · ${t("recruiting.studies", { studies: studiesText(c, language) })}`}
                </p>
                <CandidateSkills skills={c.skills} />
                <label className="checkbox">
                  <input
                    type="checkbox"
                    checked={picked.includes(c.code)}
                    disabled={!picked.includes(c.code) && picked.length >= MAX_COMPARED}
                    onChange={(event) => togglePick(c.code, event.target.checked)}
                  />
                  {t("recruiting.pick", { code: c.code })}
                </label>
                <Link
                  to={`/organizations/${encodeURIComponent(orgId)}/candidates/${encodeURIComponent(c.code)}`}
                  state={{ search: query }}
                >
                  {t("recruiting.open")}
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </main>
  );
}
