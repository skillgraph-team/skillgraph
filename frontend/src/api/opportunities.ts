/**
 * Searching the postings (backend/app/api/opportunities.py, `GET /opportunities/search`,
 * M13.6). Only postings students may see are returned (approved and open, M13.3).
 */
import { request } from "./client";

export type WorkMode = "remote" | "hybrid" | "on_site";
export type Category = "strong" | "partial" | "weak";

/** Every filter the search screen offers; an empty value means "any". */
export interface SearchFilters {
  q: string;
  skill: string;
  location: string;
  work_mode: "" | WorkMode;
  kind: "" | "internship" | "job";
  language: "" | "en" | "fr";
  category: "" | Category;
}

/** No filter: every posting. */
export const NO_FILTERS: SearchFilters = {
  q: "",
  skill: "",
  location: "",
  work_mode: "",
  kind: "",
  language: "",
  category: "",
};

export const FILTER_NAMES = [
  "q",
  "skill",
  "location",
  "work_mode",
  "kind",
  "language",
  "category",
] as const satisfies readonly (keyof SearchFilters)[];

export interface SearchItem {
  id: string;
  title: string;
  organization: string;
  kind: "internship" | "job";
  location: string | null;
  language: string;
  url: string | null;
  posted_on: string | null;
  work_mode: WorkMode;
  /** The caller's match category, if they've been matched with this posting. */
  category: Category | null;
}

export interface SearchResult {
  items: SearchItem[];
  total: number;
  page: number;
  page_size: number;
}

export const PAGE_SIZE = 20;

export function searchOpportunities(filters: SearchFilters, page: number): Promise<SearchResult> {
  const params = new URLSearchParams();
  for (const name of FILTER_NAMES) {
    const value = filters[name].trim();
    if (value) params.set(name, value);
  }
  params.set("page", String(page));
  params.set("page_size", String(PAGE_SIZE));
  return request<SearchResult>("GET", `/opportunities/search?${params.toString()}`);
}

/** Every posting matching `filters`, page after page (at most `maxPages`): for a list
 * to choose from, where the first page alone would hide the rest. */
export async function allOpportunities(filters: SearchFilters, maxPages = 10): Promise<SearchItem[]> {
  const first = await searchOpportunities(filters, 1);
  const pages = Math.min(maxPages, Math.ceil(first.total / first.page_size));
  const rest = await Promise.all(
    Array.from({ length: Math.max(0, pages - 1) }, (_, i) => searchOpportunities(filters, i + 2)),
  );
  return [first, ...rest].flatMap((result) => result.items);
}
