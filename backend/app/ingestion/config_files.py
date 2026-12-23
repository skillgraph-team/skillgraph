"""Recognises the configuration files that show a skill (M18.2, M18.4), by their path:
Docker, CI, Terraform, Kubernetes, Helm, Ansible, nginx, Apache, Prometheus, Grafana, dbt,
Prisma, and an application's database settings.

    config_kind(path, charts) -> ConfigKind(name, dull) | None

`charts`: the folders of the repo's Helm charts (`chart_folders(paths)`).

What the skill finder can use decides what is in here (app/skills/code_configs.py):
tests/ingestion/test_code_files_match_finder.py compares the two. A file meant to hold
secrets is never read, whatever its kind: `.env`, a Kubernetes Secret, Ansible's variables
and vaults, Terraform's and Helm's values.
"""

import re
from collections.abc import Iterable
from pathlib import PurePosixPath
from typing import NamedTuple

KINDS = (
    *("docker", "ci", "terraform", "kubernetes", "helm", "ansible", "nginx", "prisma"),
    *("dbt", "prometheus", "grafana", "apache", "compose", "application"),
)
"""The most telling first: a repo with many kinds gives its few places to these."""

_HOLDS_SECRETS = re.compile(
    r"secret|credential|passw|vault|^\.env|^values\b|\.tfvars", re.IGNORECASE
)
_SECRET_FOLDERS = frozenset({"secrets", "vault", "group_vars", "host_vars"})

_KUBERNETES = frozenset({"k8s", "kubernetes", "helm", "charts", "manifests", "kustomize"})
_APACHE = frozenset({"apache", "apache2", "httpd", "vhosts"} | {"sites-available", "sites-enabled"})
_ANSIBLE_PARTS = frozenset({"tasks", "handlers", "defaults", "vars", "meta", "inventory"})
_APPLICATION = re.compile(r"application([-_.]\w+)?\.(properties|ya?ml)")


class ConfigKind(NamedTuple):
    name: str
    dull: bool = False
    """Chosen only when there's no better file of its kind."""


def chart_folders(paths: Iterable[PurePosixPath]) -> frozenset[PurePosixPath]:
    return frozenset(p.parent for p in paths if p.name.lower() in ("chart.yaml", "chart.yml"))


def config_kind(path: PurePosixPath, charts: frozenset[PurePosixPath]) -> ConfigKind | None:
    name = path.name.lower()
    folders = {folder.lower() for folder in path.parts[:-1]}
    if _HOLDS_SECRETS.search(name) or folders & _SECRET_FOLDERS:
        return None
    if name.endswith((".yml", ".yaml")):
        return _yaml(path, name, folders, charts)
    kind = _by_name(name, folders)
    return ConfigKind(kind) if kind else None


def _by_name(name: str, folders: set[str]) -> str | None:
    if name == "dockerfile" or name.startswith("dockerfile.") or name.endswith(".dockerfile"):
        return "docker"
    if name == "jenkinsfile":
        return "ci"
    if name.endswith(".tf"):
        return "terraform"
    if name.endswith(".prisma"):
        return "prisma"
    if name.endswith((".conf", ".conf.j2")):
        if "nginx" in name or "nginx" in folders:
            return "nginx"
        apache = folders & _APACHE or re.search(r"apache|httpd|vhost", name)
        return "apache" if apache or name.endswith(".j2") else None
    if name == ".htaccess":
        return "apache"
    if _APPLICATION.fullmatch(name) or name in ("persistence.xml", "hibernate.cfg.xml"):
        return "application"
    return None


def _yaml(
    path: PurePosixPath, name: str, folders: set[str], charts: frozenset[PurePosixPath]
) -> ConfigKind | None:
    if re.match(r"(docker-)?compose\b", name):
        return ConfigKind("compose")
    if path.parts[:2] == (".github", "workflows") or ".circleci" in folders:
        return ConfigKind("ci")
    if name.startswith((".gitlab-ci.", ".travis.", "azure-pipelines", "bitbucket-pipelines")):
        return ConfigKind("ci")
    if name.startswith("chart."):
        return ConfigKind("helm", dull=True)  # a name and a version: its templates say more
    if "templates" in folders and any(
        parent.name == "templates" and parent.parent in charts for parent in path.parents
    ):
        return ConfigKind("helm")
    if name.startswith("dbt_project."):
        return ConfigKind("dbt")
    if "grafana" in folders or "grafana" in name:
        return ConfigKind("grafana", dull="datasources" not in path.as_posix().lower())
    alerts = re.search(r"prometheus|^alert(s|ing)?\b|^alert[_-]?rules|\.rules\.", name)
    if alerts or "prometheus" in folders:
        return ConfigKind("prometheus")
    if name.startswith("kustomization.") or folders & _KUBERNETES:
        return ConfigKind("kubernetes")
    if _APPLICATION.fullmatch(name):
        return ConfigKind("application")
    if folders & {"ansible", "playbooks", "roles"}:
        return ConfigKind("ansible", dull=bool(folders & _ANSIBLE_PARTS))
    playbook = name.startswith("playbook") or (not folders and name in ("site.yml", "site.yaml"))
    return ConfigKind("ansible") if playbook else None
