/**
 * Plan and activation-code endpoints for the pretend backend (fakeBackend.ts; M16.3):
 * every account starts free with the student limits; a code added with `addCode` turns
 * it premium once (then answers `code_already_redeemed`); any other code is
 * `code_not_found`. Organization plans aren't copied: tests cover the student's.
 */
import type { User } from "../api/auth";
import type { PlanUsage } from "../api/plans";

type Body = Record<string, unknown>;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const error = (status: number, code: string) => json({ detail: { code } }, status);

export function fakePlans() {
  const plans = new Map<string, PlanUsage>(); // user id → their plan
  const codes = new Set<string>();
  const used = new Set<string>(); // `${user id} ${code}`

  const planOf = (user: User): PlanUsage =>
    plans.get(user.id) ?? {
      plan: "free",
      plan_expires_at: null,
      limits: [
        { limit: "agent_runs_per_week", used: 3, max: 3, resets_at: "2026-12-14T00:00:00Z" },
        { limit: "documents", used: 1, max: 5, resets_at: null },
      ],
    };

  return {
    owns: (path: string) => path.startsWith("/account/plan"),
    addCode(code: string) {
      codes.add(code);
    },
    handle(method: string, path: string, body: Body, user: User | null): Response {
      if (!user) return error(401, "not_authenticated");
      if (path === "/account/plan" && method === "GET") return json(planOf(user));
      if (path === "/account/plan/redeem" && method === "POST") {
        const code = String(body.code ?? "").toUpperCase();
        if (!codes.has(code)) return error(404, "code_not_found");
        if (used.has(`${user.id} ${code}`)) return error(409, "code_already_redeemed");
        used.add(`${user.id} ${code}`);
        const premium: PlanUsage = {
          plan: "premium",
          plan_expires_at: "2027-01-12T00:00:00Z",
          limits: planOf(user).limits.map((l) => ({ ...l, max: l.max * 10 })),
        };
        plans.set(user.id, premium);
        return json(premium);
      }
      return error(404, "not_found");
    },
  };
}
