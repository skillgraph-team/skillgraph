/**
 * The student's privacy endpoints for the pretend backend (fakeBackend.ts), kept in
 * memory like the backend's rules (M14.2, M14.5, M14.7): a level above hidden needs
 * consent; turning sharing off cancels pending requests and withdraws accepted ones;
 * only a pending request can be answered (409 `not_pending`), only an accepted one
 * withdrawn. Tests set the views and requests with `setViews` / `setRequests`.
 */
import type { User } from "../api/auth";
import type { ContactRequest, ProfileViews, SharingSetting } from "../api/privacy";

type Body = Record<string, unknown>;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const error = (status: number, code: string) => json({ detail: { code } }, status);
const done = () => new Response(null, { status: 204 });

const OFF: SharingSetting = { level: "hidden", consented_at: null, text_changed: false };

export function fakePrivacy() {
  const sharing = new Map<string, SharingSetting>(); // user id → setting
  const views = new Map<string, ProfileViews[]>();
  const requests = new Map<string, ContactRequest[]>();

  function setSharing(user: User, body: Body): Response {
    const level = body.level as SharingSetting["level"];
    if (level !== "hidden" && body.consent !== true) return error(422, "sharing_consent_required");
    const setting = {
      level,
      consented_at: level === "hidden" ? null : new Date().toISOString(),
      text_changed: false,
    };
    sharing.set(user.id, setting);
    if (level === "hidden") {
      requests.set(
        user.id,
        (requests.get(user.id) ?? []).map((r) =>
          r.status === "pending" ? { ...r, status: "cancelled" }
            : r.status === "accepted" ? { ...r, status: "withdrawn" } : r,
        ),
      );
    }
    return json(setting);
  }

  function answer(user: User, id: string, action: string, body: Body): Response {
    const found = (requests.get(user.id) ?? []).find((r) => r.id === id);
    if (!found) return error(404, "not_found");
    if (action === "withdraw") {
      if (found.status !== "accepted") return error(409, "not_pending");
      found.status = "withdrawn";
      return done();
    }
    if (found.status !== "pending") return error(409, "not_pending");
    found.status = action === "accept" ? "accepted" : "declined";
    found.share_github = action === "accept" && body.share_github === true;
    return done();
  }

  function handle(method: string, path: string, body: Body, user: User | null): Response {
    if (!user) return error(401, "not_authenticated");
    if (path === "/profile/sharing") {
      if (method === "PUT") return setSharing(user, body);
      return json(sharing.get(user.id) ?? OFF);
    }
    if (path === "/profile/sharing/views") return json(views.get(user.id) ?? []);
    if (path === "/profile/contact-requests") return json(requests.get(user.id) ?? []);
    const action = /^\/profile\/contact-requests\/([^/]+)\/(accept|decline|withdraw)$/.exec(path);
    if (action && method === "POST") return answer(user, action[1] ?? "", action[2] ?? "", body);
    return error(404, "not_found");
  }

  return {
    handle,
    /** Whether `path` is one of these endpoints. */
    owns: (path: string) =>
      path.startsWith("/profile/sharing") || path.startsWith("/profile/contact-requests"),
    setViews: (user: User, items: ProfileViews[]) => views.set(user.id, items),
    setRequests: (user: User, items: ContactRequest[]) => requests.set(user.id, items),
    requestsOf: (user: User) => requests.get(user.id) ?? [],
    sharingOf: (user: User) => sharing.get(user.id) ?? OFF,
    /** As if they had saved it earlier (e.g. having agreed to an older text). */
    setSharingOf: (user: User, setting: SharingSetting) => sharing.set(user.id, setting),
  };
}
