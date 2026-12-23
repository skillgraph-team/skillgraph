"""REST routes in a server's code (M18.3), written the way its framework does.

A route counts only where a server framework is clearly used: a client's calls
(`axios.get("/users")`) look the same. Two kinds of route don't show a REST API and count
as no use at all: a health check (`/health`, `/ping`...), and a lone `GET /` on the app
itself, the "hello world" of every framework.
"""

import re

from app.skills.code_hits import Hit, hits_of
from app.skills.code_text import CodeText

_VERBS = "get|post|put|patch|delete"
_PYTHON = re.compile(rf"^[ \t]*@\w+\.(?:{_VERBS}|route|api_route)\(", re.MULTILINE)
_JAVASCRIPT = re.compile(
    rf"^[ \t]*\w*(?:app|router|server|routes|fastify)\.(?:{_VERBS})\([ \t]*[\"'`]",
    re.MULTILINE | re.IGNORECASE,
)
_FASTIFY = re.compile(rf"^[ \t]*fastify\.(?:{_VERBS})\([ \t]*[\"'`]", re.MULTILINE)
_NEST = re.compile(r"^[ \t]*@(?:Get|Post|Put|Patch|Delete)\(", re.MULTILINE)
_SPRING = re.compile(r"^[ \t]*@(?:Get|Post|Put|Patch|Delete)Mapping\b", re.MULTILINE)
_CSHARP = re.compile(
    r"^[ \t]*(?:\[Http(?:Get|Post|Put|Patch|Delete)\b|\w+\.Map(?:Get|Post|Put|Patch|Delete)\()",
    re.MULTILINE,
)
_LARAVEL = re.compile(rf"^[ \t]*Route::(?:{_VERBS}|apiResource)\(", re.MULTILINE)
_GO_VERB = re.compile(
    r"^[ \t]*\w+\.(?:GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete)\([ \t]*[\"`]",
    re.MULTILINE,
)
_GO_HANDLE = re.compile(r"^[ \t]*\w+\.(?:HandleFunc|Handle)\([ \t]*[\"`]", re.MULTILINE)

_JS_SERVERS = frozenset(
    {"express", "fastify", "koa-router", "@koa/router", "hono", "restify", "polka"}
)
_GO_SERVERS = ("github.com/gin-gonic/gin", "github.com/labstack/echo", "github.com/go-chi/chi",
               "github.com/gofiber/fiber")  # fmt: skip

_FIRST_STRING = re.compile(r"[\"'`]([^\"'`\n]{0,200})[\"'`]")
_GO_METHOD = re.compile(r"(?:GET|POST|PUT|PATCH|DELETE)[ \t]+")
_HEALTH = re.compile(
    r"/?(?:api/)?(?:_?health(?:z|check|-check)?|ping|status|ready|readyz|live|livez|hello)/?",
    re.IGNORECASE,
)
_ROOT_GET = re.compile(r"\W*(?:app|server|fastify|r|e|http|mux)\.(?:get|route|mapget|handle\w*)\(",
                       re.IGNORECASE)  # fmt: skip


def routes_in(source: CodeText, imported: set[str], packages: set[str]) -> list[Hit]:
    """`imported`: the skills of the packages this file imports; `packages`: their names."""
    patterns = _patterns(source, imported, packages)
    lines: list[int] = []
    health: list[int] = []
    lone_root: list[int] = []
    for pattern in patterns:
        for m in pattern.finditer(source.code):
            line_end = source.text.find("\n", m.end())
            rest = source.text[m.start() : line_end if line_end >= 0 else len(source.text)]
            found = _FIRST_STRING.search(rest)
            path = _GO_METHOD.sub("", found.group(1), count=1) if found else None
            if source.suffix == ".go" and not (path or "").startswith("/"):
                continue  # http.Get("https://...") is a client's call
            line = source.line_at(m.end() - 1)
            if path is not None and _HEALTH.fullmatch(path):
                health.append(line)
            elif path in ("", "/") and _ROOT_GET.match(rest):
                lone_root.append(line)
            else:
                lines.append(line)
    if lines:
        return hits_of("rest-api", lines + lone_root)
    trivial = lone_root + health
    return [Hit("rest-api", 0, trivial)] if trivial else []


def _patterns(source: CodeText, imported: set[str], packages: set[str]) -> list[re.Pattern[str]]:
    code, suffix = source.code, source.suffix
    if suffix == ".py":
        # A Flask route may serve web pages: only one that returns JSON is an API.
        api = "fastapi" in imported or ("flask" in imported and "jsonify" in code)
        return [_PYTHON] if api else []
    if suffix in (".js", ".mjs", ".cjs", ".ts"):
        if packages & _JS_SERVERS:
            return [_JAVASCRIPT]
        if "nestjs" in imported and "@Controller" in code:
            return [_NEST]
        return [_FASTIFY]  # a plugin gets `fastify` as an argument, without an import
    if suffix in (".java", ".kt"):
        return [_SPRING] if "@RestController" in code else []
    if suffix == ".cs":
        return [_CSHARP]
    if suffix == ".php":
        return [_LARAVEL] if source.path.endswith("routes/api.php") else []
    if suffix == ".go":
        framework = any(p.startswith(_GO_SERVERS) for p in packages)
        # net/http also serves pages: the file must deal with JSON.
        plain = "net/http" in packages and "encoding/json" in packages
        router = any(p.startswith("github.com/gorilla/mux") for p in packages)
        return ([_GO_VERB] if framework else []) + ([_GO_HANDLE] if plain or router else [])
    return []
