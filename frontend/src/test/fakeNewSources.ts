/**
 * The M12 endpoints for the pretend backend (fakeBackend.ts; M12.8): certificate upload and
 * its link check, portfolio consent and import, the weekly update switch, and the profile
 * history. State is per user. Tests choose what the link check finds (`linkResult`) and
 * what the history holds (`setHistory`).
 */
import type { User } from "../api/auth";
import type { ProfileChange } from "../api/history";
import type { LinkStatus, SourceSummary } from "../api/sources";

type Body = Record<string, unknown>;
interface Account {
  user: User;
  sources: SourceSummary[];
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
const error = (status: number, code: string) =>
  json({ detail: { code } }, status);

export function fakeNewSources() {
  const portfolioConsent = new Map<string, string>(); // user id → when
  const resync = new Map<string, boolean>();
  const history = new Map<string, ProfileChange[]>();
  const state: { linkResult: LinkStatus } = { linkResult: "checked" };
  let next = 1;

  const certificate = (s: SourceSummary) => ({
    id: s.id,
    title: s.title,
    details: { link_status: s.link_status },
  });

  return {
    state,
    setHistory(user: User, items: ProfileChange[]) {
      history.set(user.id, structuredClone(items));
    },
    owns: (path: string) =>
      path.startsWith("/profile/history") ||
      path === "/profile/portfolio-consent" ||
      path === "/profile/resync" ||
      path === "/sources/certificate" ||
      path === "/sources/portfolio" ||
      path.endsWith("/certificate-check"),
    handle(
      method: string,
      path: string,
      body: Body,
      account: Account | null,
    ): Response {
      if (!account) return error(401, "not_authenticated");
      const id = account.user.id;
      if (path.startsWith("/profile/history")) {
        const query = new URL(path, "http://fake").searchParams;
        const page = Number(query.get("page") ?? 1);
        const size = Number(query.get("page_size") ?? 20);
        const items = history.get(id) ?? [];
        return json({
          items: items.slice((page - 1) * size, page * size),
          total: items.length,
          page,
          page_size: size,
        });
      }
      if (path === "/profile/resync") {
        if (method === "PUT") resync.set(id, Boolean(body.enabled));
        return json({ enabled: resync.get(id) ?? true });
      }
      if (path === "/profile/portfolio-consent") {
        if (method === "PUT" && !portfolioConsent.has(id))
          portfolioConsent.set(id, "2026-12-13T10:00:00Z");
        if (method === "DELETE") {
          portfolioConsent.delete(id);
          account.sources = account.sources.filter(
            (s) => s.kind !== "portfolio",
          );
          return new Response(null, { status: 204 });
        }
        return json({ consented_at: portfolioConsent.get(id) ?? null });
      }
      if (path === "/sources/portfolio" && method === "POST") {
        if (!portfolioConsent.has(id))
          return error(403, "portfolio_consent_required");
        const url = String(body.url);
        if (url.includes("localhost"))
          return error(422, "portfolio_address_refused");
        const source: SourceSummary = {
          id: `portfolio-${next++}`,
          kind: "portfolio",
          title: "Sam's portfolio",
          language: "en",
          url,
          created_at: "2026-12-13T10:00:00Z",
        };
        account.sources = [
          source,
          ...account.sources.filter((s) => s.kind !== "portfolio"),
        ];
        return json(source);
      }
      if (path === "/sources/certificate" && method === "POST") {
        const source: SourceSummary = {
          id: `certificate-${next++}`,
          kind: "certificate",
          title: "Python for Data Science",
          language: "en",
          url: null,
          link_status: "unchecked",
          created_at: "2026-12-13T10:00:00Z",
        };
        account.sources = [source, ...account.sources];
        return json(certificate(source), 201);
      }
      const check = /^\/sources\/([^/]+)\/certificate-check$/.exec(path);
      if (check && method === "POST") {
        const source = account.sources.find((s) => s.id === check[1]);
        if (!source) return error(404, "not_found");
        source.link_status = state.linkResult;
        return json(certificate(source));
      }
      return error(404, "not_found");
    },
  };
}
