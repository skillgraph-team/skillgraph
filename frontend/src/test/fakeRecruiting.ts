/**
 * The recruiter endpoints for the pretend backend (fakeBackend.ts), kept simple: the
 * skill list, candidate search (a candidate must have every requested skill; the status
 * and confidence floors aren't re-checked), one card by code (404
 * `candidate_not_found`), a comparison tests set with `setComparison`, and contact
 * requests (one pending per code: 409 `already_requested`). Membership and verification
 * are the organizations fake's job and aren't re-checked here.
 */
import type { User } from "../api/auth";
import type { SkillName } from "../api/matches";
import type { CandidateCard, Comparison, SentRequest } from "../api/recruiting";

type Body = Record<string, unknown>;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const error = (status: number, code: string) => json({ detail: { code } }, status);

export function fakeRecruiting() {
  let catalog: SkillName[] = [];
  let candidates: CandidateCard[] = [];
  let comparison: Comparison | null = null;
  const sent: (SentRequest & { message: string; opportunity_id: string | null })[] = [];

  function handle(method: string, path: string, body: Body, user: User | null): Response {
    if (!user) return error(401, "not_authenticated");
    if (path === "/skills/catalog") return json(catalog);
    const url = new URL(path, "http://fake");
    const route = /^\/organizations\/[^/]+\/(candidates|contacts)(?:\/([^/]+))?(?:\/(contact))?$/
      .exec(url.pathname);
    if (!route) return error(404, "not_found");
    const [, what, code, contact] = route;

    if (what === "contacts") return json(sent);
    if (!code && method === "GET") {
      const wanted = url.searchParams.getAll("skill");
      return json(candidates.filter((c) =>
        wanted.every((w) => c.skills.some((s) => s.skill_id === w))));
    }
    if (code === "compare" && method === "POST") {
      return comparison ? json(comparison) : error(404, "not_found");
    }
    const card = candidates.find((c) => c.code === code);
    if (!card) return error(404, "candidate_not_found");
    if (!contact) return json(card);
    if (sent.some((r) => r.code === code && r.status === "pending")) {
      return error(409, "already_requested");
    }
    const request = {
      id: `req-${String(sent.length + 1)}`, code: card.code, status: "pending" as const,
      contact: null, created_at: new Date().toISOString(),
      message: String(body.message), opportunity_id: (body.opportunity_id as string | null) ?? null,
    };
    sent.unshift(request);
    return json(request, 201);
  }

  return {
    handle,
    /** Whether `path` is one of these endpoints. */
    owns: (path: string) =>
      path === "/skills/catalog" || /^\/organizations\/[^/]+\/(candidates|contacts)/.test(path),
    setCatalog: (skills: SkillName[]) => { catalog = skills; },
    setCandidates: (cards: CandidateCard[]) => { candidates = cards; },
    setComparison: (result: Comparison | null) => { comparison = result; },
    /** The requests sent so far, newest first; tests change their status. */
    sent,
  };
}
