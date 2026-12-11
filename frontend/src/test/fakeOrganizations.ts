/**
 * The organization, posting and moderation endpoints for the pretend backend
 * (fakeBackend.ts), kept in memory like the backend's rules (M13.2, M13.3): members see
 * their organizations; only a verified employer's members post; edits go back to
 * `pending`; withdrawn is final; only platform admins verify, approve and reject.
 * The own-organization rule for admins and member management aren't copied.
 */
import type { User } from "../api/auth";
import type { Analytics, Cohort, Training } from "../api/institutions";
import type { Organization, Posting } from "../api/organizations";

type Body = Record<string, unknown>;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const error = (status: number, code: string) => json({ detail: { code } }, status);

export function fakeOrganizations() {
  const organizations: Organization[] = [];
  const members = new Map<string, Set<string>>(); // organization id → user ids
  const postings: Posting[] = [];
  const cohorts = new Map<string, Cohort[]>(); // organization id → its cohorts (M15.5)
  /** What analytics and training answer (M15.5); tests set them. */
  const institution: { analytics: Analytics | null; training: Training | null } = {
    analytics: null,
    training: null,
  };
  let next = 1;

  const view = (o: Organization, user: User): Organization => ({
    ...o,
    my_role: members.get(o.id)?.has(user.id) ? "admin" : null,
  });

  function handle(method: string, path: string, body: Body, user: User | null): Response {
    if (!user) return error(401, "not_authenticated");

    if (path.startsWith("/admin")) {
      if (!user.is_platform_admin) return error(403, "not_allowed");
      if (method === "GET" && path === "/admin/organizations?unverified=true")
        return json(organizations.filter((o) => !o.verified).map((o) => view(o, user)));
      if (method === "GET" && path === "/admin/postings?status=pending")
        return json(postings.filter((p) => p.status === "pending"));
      const verify = /^\/admin\/organizations\/([^/]+)\/verify$/.exec(path);
      const found = verify && organizations.find((o) => o.id === verify[1]);
      if (method === "POST" && found) {
        found.verified = true;
        found.verified_at = new Date().toISOString();
        return json(view(found, user));
      }
      const decide = /^\/admin\/postings\/([^/]+)\/(approve|reject)$/.exec(path);
      const posting = decide && postings.find((p) => p.id === decide[1]);
      if (method === "POST" && decide && posting) {
        if (posting.status !== "pending") return error(409, "not_pending");
        posting.status = decide[2] === "approve" ? "approved" : "rejected";
        posting.rejection_reason =
          decide[2] === "reject" ? (body.reason as Posting["rejection_reason"]) : null;
        return json(posting);
      }
      return error(404, "not_found");
    }

    if (method === "GET" && path === "/organizations")
      return json(organizations.filter((o) => members.get(o.id)?.has(user.id)).map((o) => view(o, user)));
    if (method === "POST" && path === "/organizations") {
      const created: Organization = {
        id: `org-${next++}`,
        name: String(body.name),
        kind: body.kind as Organization["kind"],
        verified: false,
        verified_at: null,
        created_at: new Date().toISOString(),
        my_role: "admin",
      };
      organizations.push(created);
      members.set(created.id, new Set([user.id]));
      return json(created, 201);
    }

    const inst = /^\/organizations\/([^/]+)\/(cohorts|analytics)(\/training)?(\?.*)?$/.exec(path);
    if (inst) {
      const owner = organizations.find((o) => o.id === inst[1]);
      if (!owner || !members.get(owner.id)?.has(user.id)) return error(404, "not_found");
      if (!owner.verified || owner.kind === "employer") return error(403, "not_allowed");
      const list = cohorts.get(owner.id) ?? [];
      if (inst[2] === "cohorts" && method === "GET") return json(list);
      if (inst[2] === "cohorts" && method === "POST") {
        const created: Cohort = {
          id: `cohort-${next++}`,
          name: String(body.name),
          code: `CODE${String(next).padStart(4, "2")}`,
          closed: false,
          created_at: new Date().toISOString(),
          linked: null,
        };
        cohorts.set(owner.id, [created, ...list]);
        return json(created, 201);
      }
      if (inst[3] && method === "POST") return json(institution.training);
      if (method === "GET") return json(institution.analytics);
      return error(404, "not_found");
    }

    const match = /^\/organizations\/([^/]+)(\/postings)?(?:\/([^/]+))?(\/withdraw)?$/.exec(path);
    const org = match && organizations.find((o) => o.id === match[1]);
    if (!match || !org || !members.get(org.id)?.has(user.id)) return error(404, "not_found");
    const [, , list, postingId, withdraw] = match;
    if (!list) return json(view(org, user));
    if (method === "GET") return json(postings.filter((p) => p.organization_id === org.id));

    const canPost = org.verified && org.kind === "employer";
    const posting = postings.find((p) => p.id === postingId && p.organization_id === org.id);
    if (method === "POST" && withdraw) {
      if (!posting) return error(404, "posting_not_found");
      posting.status = "withdrawn";
      return json(posting);
    }
    if (!canPost) return error(403, "not_allowed");
    if (method === "POST") {
      const created: Posting = {
        ...(body as unknown as Posting),
        id: `posting-${next++}`,
        organization_id: org.id,
        organization: org.name,
        posted_on: null,
        status: "pending",
        rejection_reason: null,
        created_at: new Date().toISOString(),
      };
      postings.push(created);
      return json(created, 201);
    }
    if (method === "PATCH") {
      if (!posting) return error(404, "posting_not_found");
      if (posting.status === "withdrawn") return error(409, "posting_withdrawn");
      Object.assign(posting, body, { status: "pending", rejection_reason: null });
      return json(posting);
    }
    return error(404, "not_found");
  }

  return { handle, organizations, postings, cohorts, institution };
}
