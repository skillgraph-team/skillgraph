/**
 * Your next commit (backend/app/api/next_commit.py, M19.1): one small change to one of the
 * user's repositories, and how many of their good matches it helps with; or why there is none.
 */
import { request } from "./client";
import type { SkillName } from "./matches";

export interface CommitSuggestion {
  /** The text's key: `next_commit.change.<change>`. */
  change: "tests" | "ci" | "docker" | "sql" | "rest_api" | "typescript";
  /** What the change shows. */
  skill: SkillName;
  repo: { source_id: string; name: string; url: string };
  /** Strong and partial matches where it closes a gap, of `matches` in all. */
  helps: number;
  /** Those among them that require it. */
  required: number;
  matches: number;
  /** At most 3, those that require it first. */
  examples: { id: string; title: string }[];
}

export type NoSuggestion =
  | "no_repos"
  | "repos_not_read"
  | "no_matches"
  | "no_good_matches"
  | "nothing";

export type NextCommit =
  | { suggestion: CommitSuggestion; reason: null }
  | { suggestion: null; reason: NoSuggestion };

export function getNextCommit(): Promise<NextCommit> {
  return request<NextCommit>("GET", "/next-commit");
}
