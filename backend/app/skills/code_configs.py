"""Skills shown by a tool's configuration files (M18.3): Docker, CI, Kubernetes, Helm,
Ansible, nginx, Apache, Prometheus, Grafana, dbt, Prisma.

A file name is never enough: the file must have the instructions that make the tool do
something. `configs_in(source)` returns `Hit`s, the best lines first.
"""

import re

from app.skills.code_hits import Hit, hits_of, matches
from app.skills.code_text import CodeText

_DOCKER_FROM = re.compile(r"^FROM[ \t]+\S", re.MULTILINE | re.IGNORECASE)
_DOCKER_STEP = re.compile(r"^(?:RUN|COPY|ADD|CMD|ENTRYPOINT)[ \t]+\S", re.MULTILINE | re.IGNORECASE)
_COMPOSE = re.compile(r"^[ \t]+(?:image|build|ports|volumes|depends_on):", re.MULTILINE)
_CI_STEP = re.compile(r"^[ \t]*-?[ \t]*(?:run|uses):[ \t]*\S", re.MULTILINE)
_CI_JOBS = re.compile(r"^jobs:", re.MULTILINE)
_GITLAB_STEP = re.compile(r"^[ \t]+(?:script|stage|image):", re.MULTILINE)
_JENKINS_STEP = re.compile(r"^[ \t]*(?:sh|bat|stage|steps|checkout)\b", re.MULTILINE)
_K8S_KIND = re.compile(r"^kind:[ \t]*[A-Z]\w+", re.MULTILINE)
_K8S_API = re.compile(r"^apiVersion:[ \t]*\S", re.MULTILINE)
_HELM_VALUE = re.compile(r"\{\{-?[^}\n]{0,200}(?:\.(?:Values|Release|Chart)\.|\binclude\b)")
_HELM_CHART = re.compile(r"^(?:name|version):", re.MULTILINE)
_HELM_DEPENDENCY = re.compile(r"^dependencies:[ \t]*$", re.MULTILINE)
_ANSIBLE_HOSTS = re.compile(r"^[ \t]*-?[ \t]*hosts:", re.MULTILINE)
_ANSIBLE_TASK = re.compile(r"^[ \t]+-[ \t]+name:[ \t]*\S", re.MULTILINE)
_ANSIBLE_MODULE = re.compile(
    r"^[ \t]+(?:- )?(?:(?:ansible|community)\.\w+\.\w+|apt|yum|dnf|copy|template|service|systemd"
    r"|file|lineinfile|docker_container):",
    re.MULTILINE,
)
_SCRAPE = re.compile(r"^scrape_configs:", re.MULTILINE)
_SCRAPE_JOB = re.compile(r"^[ \t]*-[ \t]+job_name:", re.MULTILINE)
_ALERT = re.compile(r"^[ \t]+-[ \t]+alert:[ \t]*\S", re.MULTILINE)
_ALERT_WHEN = re.compile(r"^[ \t]+expr:", re.MULTILINE)
_GRAFANA = re.compile(r"^datasources:", re.MULTILINE)
_GRAFANA_SOURCE = re.compile(r"^[ \t]+-?[ \t]*type:[ \t]*\S", re.MULTILINE)
_DBT_PROJECT = re.compile(
    r"^(?:config-version|model-paths|source-paths|models|seeds):", re.MULTILINE
)
_DBT_MODEL = re.compile(r"\{\{-?[ \t]*(?:ref|source|config)\(")
_NGINX = re.compile(r"^[ \t]*(?:server|location|proxy_pass|listen|upstream)\b", re.MULTILINE)
_APACHE = re.compile(
    r"^[ \t]*(?:<(?:VirtualHost|Directory|Location|IfModule)\b[^>\n]*>|RewriteEngine[ \t]+On\b"
    r"|Rewrite(?:Rule|Cond)[ \t]+\S|DocumentRoot[ \t]+[\"/]|ProxyPass(?:Reverse)?[ \t]+/)",
    re.MULTILINE | re.IGNORECASE,
)
_PRISMA = re.compile(r"^model[ \t]+\w+[ \t]*\{", re.MULTILINE)


def configs_in(source: CodeText) -> list[Hit]:
    name, path = source.name.lower(), source.path.lower()
    if name.startswith("dockerfile") or name.endswith(".dockerfile"):
        steps = matches(source, _DOCKER_STEP)
        return hits_of("docker", steps) if _DOCKER_FROM.search(source.code) else []
    if name == "jenkinsfile":
        return hits_of("jenkins ci-cd", matches(source, _JENKINS_STEP))
    if source.suffix == ".prisma":
        return hits_of("prisma", matches(source, _PRISMA))
    if source.suffix == ".sql":
        return hits_of("dbt", matches(source, _DBT_MODEL))
    if source.suffix in (".conf", ".j2", ".htaccess"):
        if "nginx" in path:
            return hits_of("nginx", matches(source, _NGINX))
        return hits_of("apache-http-server", matches(source, _APACHE))
    if source.suffix in (".yml", ".yaml"):
        return _yaml(source, name, path)
    return []


def _yaml(source: CodeText, name: str, path: str) -> list[Hit]:
    code = source.code
    if path.startswith(".github/workflows/"):
        steps = matches(source, _CI_STEP) if _CI_JOBS.search(code) else []
        run_first = sorted(steps, key=lambda n: "run:" not in source.lines[n - 1])
        return hits_of("github-actions ci-cd", run_first)
    if name == ".gitlab-ci.yml":
        return hits_of("gitlab-ci ci-cd", matches(source, _GITLAB_STEP))
    if "compose" in name and re.search(r"^services:", code, re.MULTILINE):
        return hits_of("docker", matches(source, _COMPOSE))
    if name in ("chart.yaml", "chart.yml"):
        return _helm_chart(source)
    if name in ("dbt_project.yml", "dbt_project.yaml"):
        return hits_of("dbt", matches(source, _DBT_PROJECT))
    if _SCRAPE.search(code):
        return hits_of("prometheus", matches(source, _SCRAPE_JOB))
    if _ALERT_WHEN.search(code) and _ALERT.search(code):
        return hits_of("prometheus", matches(source, _ALERT))
    if _K8S_API.search(code):
        if _GRAFANA.search(code):
            return hits_of("grafana", matches(source, _GRAFANA_SOURCE))
        kubernetes = hits_of("kubernetes", matches(source, _K8S_KIND))
        helm = hits_of("helm", matches(source, _HELM_VALUE)) if "templates/" in path else []
        return kubernetes + helm
    if _ANSIBLE_HOSTS.search(code):
        modules = matches(source, _ANSIBLE_MODULE)
        tasks = hits_of("ansible", matches(source, _ANSIBLE_TASK))
        return [Hit(h.skill_id, h.uses, modules + h.lines) for h in tasks]
    return []


def _helm_chart(source: CodeText) -> list[Hit]:
    """Its name and version alone say little: any chart has them."""
    dependencies = hits_of("helm", matches(source, _HELM_DEPENDENCY))
    if dependencies or not _K8S_API.search(source.code):
        return dependencies
    return [Hit("helm", 0, matches(source, _HELM_CHART))]
