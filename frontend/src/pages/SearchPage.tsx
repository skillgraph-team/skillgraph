/**
 * Search postings (/opportunities/search, logged-in users; M13.7).
 *
 * The page address holds the search (`?q=python&kind=internship&page=2`), so a search can
 * be bookmarked or shared and Back works: the address is the only source of truth.
 * 1. On load and whenever the address changes, the filters are read from it and
 *    GET /opportunities/search runs.
 * 2. The form (components/SearchForm.tsx) starts from the address and is remounted when
 *    it changes; **Search** writes the filled filters to it (back to page 1), which
 *    triggers step 1. **Clear the filters** empties it.
 * 3. Results show the caller's match category when they've been matched (linking to the
 *    match), else "Not matched yet" and the posting's own link if it has one.
 * The skill filter offers the user's own shown skills (GET /skills).
 */
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useSearchParams } from "react-router";

import { type ErrorKey, errorKey } from "../api/errors";
import {
  FILTER_NAMES,
  PAGE_SIZE,
  type SearchFilters,
  type SearchResult,
  searchOpportunities,
} from "../api/opportunities";
import { listSkills, type Skill } from "../api/skills";
import { SearchForm } from "../components/SearchForm";
import { safeHttpUrl } from "../links/safeUrl";

function filtersFrom(params: URLSearchParams): SearchFilters {
  const read = (name: string) => params.get(name) ?? "";
  return {
    q: read("q"),
    skill: read("skill"),
    location: read("location"),
    work_mode: read("work_mode") as SearchFilters["work_mode"],
    kind: read("kind") as SearchFilters["kind"],
    language: read("language") as SearchFilters["language"],
    category: read("category") as SearchFilters["category"],
  };
}

export function SearchPage() {
  const { t } = useTranslation();
  const [params, setParams] = useSearchParams();
  const [result, setResult] = useState<SearchResult | null>(null);
  const [failure, setFailure] = useState<ErrorKey | null>(null);
  const [skills, setSkills] = useState<Skill[]>([]);
  const page = Math.max(1, Number(params.get("page")) || 1);
  const key = params.toString();

  useEffect(() => {
    listSkills()
      .then((all) => setSkills(all.filter((s) => !s.hidden)))
      .catch(() => setSkills([])); // the filter is optional; the search still works
  }, []);

  useEffect(() => {
    searchOpportunities(filtersFrom(new URLSearchParams(key)), page)
      .then((found) => {
        setResult(found);
        setFailure(null);
      })
      .catch((error: unknown) => setFailure(errorKey(error)));
  }, [key, page]);

  function go(filters: SearchFilters, toPage = 1) {
    const next = new URLSearchParams();
    for (const n of FILTER_NAMES) if (filters[n].trim()) next.set(n, filters[n].trim());
    if (toPage > 1) next.set("page", String(toPage));
    setParams(next);
  }

  const pages = result ? Math.max(1, Math.ceil(result.total / PAGE_SIZE)) : 1;

  return (
    <main className="profile-page">
      <p>
        <Link to="/matches">{t("search.back")}</Link>
      </p>
      <h1>{t("search.title")}</h1>
      <p>{t("search.intro")}</p>
      <SearchForm
        key={key}
        initial={filtersFrom(params)}
        skills={skills}
        onSearch={(filters) => go(filters)}
      />
      {failure && <p className="alert alert-error" role="alert">{t(failure)}</p>}
      {!result && !failure && <p className="loading" role="status">{t("matches.loading")}</p>}
      {result && (
        <section aria-live="polite" className="stack">
          <p role="status">{t("search.results", { count: result.total })}</p>
          {result.total === 0 && <p className="empty-state">{t("search.none")}</p>}
          <ul className="entries">
            {result.items.map((item) => (
              <li key={item.id} className="entry match-card">
                {item.category ? (
                  <Link to={`/matches/${encodeURIComponent(item.id)}`}><bdi>{item.title}</bdi></Link>
                ) : (
                  <bdi>{item.title}</bdi>
                )}
                <span className="dates">
                  <bdi>{item.organization}</bdi>
                  {item.location && <>{" · "}<bdi>{item.location}</bdi></>}
                  {" · "}{t(`search.kinds.${item.kind}`)}
                  {" · "}{t(`search.work_modes.${item.work_mode}`)}
                </span>
                {item.category ? (
                  <span className={`match-category match-${item.category}`}>
                    {t(`matches.category.${item.category}`)}
                  </span>
                ) : (
                  <span>{t("search.not_matched")}</span>
                )}
                {!item.category && item.url && (
                  <a href={safeHttpUrl(item.url)} target="_blank" rel="noreferrer">{t("matches.see_posting")}</a>
                )}
              </li>
            ))}
          </ul>
          {pages > 1 && (
            <nav className="buttons" aria-label={t("search.pages")}>
              <button type="button" disabled={page <= 1} onClick={() => go(filtersFrom(params), page - 1)}>
                {t("search.previous")}
              </button>
              <span>{t("search.page", { page, pages })}</span>
              <button type="button" disabled={page >= pages} onClick={() => go(filtersFrom(params), page + 1)}>
                {t("search.next")}
              </button>
            </nav>
          )}
        </section>
      )}
    </main>
  );
}
