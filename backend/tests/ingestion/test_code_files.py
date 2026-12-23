"""Tests for choosing which code files of a repo we read (M18.2)."""

from collections import Counter
from typing import Any

import pytest

from app.ingestion.code_files import (
    MAX_CODE_FILES,
    choose_code_files,
    looks_generated,
    unread_languages,
)


def tree(*paths: str, size: int = 2_000, mode: str = "100644") -> list[dict[str, Any]]:
    return [{"path": path, "type": "blob", "mode": mode, "size": size} for path in paths]


def chosen(entries: list[dict[str, Any]], **languages: int) -> list[str]:
    return [file.path for file in choose_code_files(entries, languages)]


@pytest.mark.parametrize(
    "path",
    [
        "web/node_modules/react/index.js",
        "Vendor/lib.php",
        "static/jquery-3.7.1.js",
        "static/app.min.js",
        "api/user_pb2.py",
        "lib/user.g.dart",
        "types/index.d.ts",
        "shop/migrations/0001_initial.py",
        "alembic/versions/ab12_users.py",
        "Migrations/20260101_Init.cs",
        "prisma/migrations/1/migration.sql",
        "drizzle/0002_schema.sql",
        "package-lock.json",
        "poetry.lock",
        ".ipynb_checkpoints/analysis-checkpoint.ipynb",
        "logo.png",
        "index.html",
        ".env",
        "prod.tfvars",
        "config/settings.yml",
        "k8s/secret.yaml",
        "k8s/db-credentials.yml",
        "ansible/group_vars/all.yml",
        "ansible/vault.yml",
        "charts/shop/values.yaml",
        "secrets/application.properties",
        ".env.prisma",
        "etc/app.conf",
    ],
)
def test_never_chosen(path: str) -> None:
    assert chosen(tree(path)) == []


def test_very_large_almost_empty_and_linked_files_are_left_out() -> None:
    entries = (
        tree("big.py", size=60_001) + tree("empty.py", size=0) + tree("link.py", mode="120000")
    )
    folder = [{"path": "folder.py", "type": "tree"}]

    assert chosen(entries + folder + tree("fine.py", size=60_000)) == ["fine.py"]


@pytest.mark.parametrize(
    ("path", "language"),
    [
        ("a.py", "Python"),
        ("a.tsx", "TypeScript"),
        ("a.jsx", "JavaScript"),
        ("A.java", "Java"),
        ("a.kt", "Kotlin"),
        ("a.cs", "C#"),
        ("a.vue", "Vue"),
        ("a.sql", "SQL"),
        ("a.sh", "Shell"),
        ("database/migrations/create_users.php", "PHP"),  # Laravel's are written by hand
        ("Dockerfile", None),
        ("docker-compose.dev.yml", None),
        ("compose.yaml", None),
        (".github/workflows/ci.yml", None),
        ("infra/main.tf", None),
        ("k8s/deployment.yaml", None),
        ("nginx/default.conf", None),
        ("Jenkinsfile", None),
        (".gitlab-ci.yml", None),
        ("monitoring/prometheus.yml", None),
        ("alerts.yml", None),
        ("grafana/ds.yml", None),
        ("dbt/dbt_project.yml", None),
        ("models/a.sql", "SQL"),
        ("node.ino", "C++"),
        ("public/.htaccess", None),
        ("conf/httpd.conf", None),
        ("sites-available/shop.conf", None),
        ("templates/shop.conf.j2", None),
        ("prisma/schema.prisma", None),
        ("src/main/resources/application.properties", None),
        ("src/main/resources/application-dev.yml", None),
        ("src/main/resources/META-INF/persistence.xml", None),
        ("hibernate.cfg.xml", None),
        ("site.yml", None),
        ("playbook-web.yml", None),
        ("roles/web/tasks/main.yml", None),
        ("mychart/Chart.yaml", None),
    ],
)
def test_language_or_none_for_configuration(path: str, language: str | None) -> None:
    [file] = choose_code_files(tree(path), {})

    assert (file.path, file.language) == (path, language)


def test_notebooks_are_chosen_but_do_not_crowd_out_the_scripts() -> None:
    notebooks = tree(*(f"notebooks/n{n}.ipynb" for n in range(20)), size=390_000)
    entries = notebooks + tree(*(f"src/s{n}.py" for n in range(20)))
    files = choose_code_files(entries, {"Jupyter Notebook": 9_000_000, "Python": 40_000})

    assert Counter(file.language for file in files) == {"Jupyter Notebook": 6, "Python": 6}
    assert chosen(tree("big.ipynb", size=400_001)) == []


def test_header_files_follow_the_repos_languages() -> None:
    assert choose_code_files(tree("a.h"), {"C++": 5, "C": 1})[0].language == "C++"
    assert choose_code_files(tree("a.h"), {"C": 5})[0].language == "C"
    assert choose_code_files(tree("a.m"), {"MATLAB": 5})[0].language == "MATLAB"
    assert choose_code_files(tree("a.m"), {}) == []


def test_places_are_shared_between_languages_and_configuration() -> None:
    entries = tree(
        *(f"api/module{n}.py" for n in range(30)),
        *(f"web/part{n}.ts" for n in range(30)),
        "scripts/deploy.sh",
        *(f".github/workflows/w{n}.yml" for n in range(9)),
        "Dockerfile",
        "main.tf",
    )
    files = choose_code_files(entries, {"Python": 70_000, "TypeScript": 30_000})
    counts = Counter(file.language for file in files)

    assert len(files) == MAX_CODE_FILES
    assert counts == {"Python": 6, "TypeScript": 2, "Shell": 1, None: 3}
    assert {"Dockerfile", "main.tf"} <= {file.path for file in files}  # one of each kind


def test_a_repo_of_configuration_only_fills_every_place() -> None:
    assert len(chosen(tree(*(f"k8s/service{n}.yaml" for n in range(20))))) == MAX_CODE_FILES


def test_roles_are_spread_and_dull_files_come_last() -> None:
    entries = tree(
        *(f"app/routes/r{n}.py" for n in range(20)),
        "app/models/user.py",
        "app/services/mail.py",
        "tests/test_users.py",
        "manage.py",
        "app/__init__.py",
    )
    found = chosen(entries, Python=1)

    assert {"app/models/user.py", "app/services/mail.py", "tests/test_users.py"} <= set(found[:4])
    assert "manage.py" not in found and "app/__init__.py" not in found


def test_tests_and_workflows_do_not_crowd_out_the_code() -> None:
    entries = tree(
        *(f"src/part{n}/app.test.ts" for n in range(20)),
        *(f"src/part{n}/thing.ts" for n in range(20)),
        *(f".github/workflows/w{n}.yml" for n in range(9)),
    )
    found = chosen(entries, TypeScript=1)

    assert sum(path.endswith(".test.ts") for path in found) == 2
    assert sum(path.endswith(".yml") for path in found) == 1


def test_same_choice_whatever_the_order_of_the_list() -> None:
    entries = tree(*(f"src/{name}{n}.py" for name in "abc" for n in range(9)), "Dockerfile")

    assert chosen(entries, Python=1) == chosen(entries[::-1], Python=1)


def test_generated_text_is_recognised() -> None:
    assert looks_generated("// Code generated by protoc-gen-go. DO NOT EDIT.\npackage x\n")
    assert looks_generated("var a=1;" * 500)
    assert not looks_generated("def generate(report):\n    return report\n")
    assert not looks_generated("")


def test_with_many_kinds_of_configuration_the_most_telling_ones_get_the_places() -> None:
    entries = tree(
        *(f"src/s{n}.py" for n in range(20)),
        "application.yml",
        "docker-compose.yml",
        "public/.htaccess",
        "main.tf",
        "Dockerfile",
        "k8s/web.yaml",
    )
    files = choose_code_files(entries, {"Python": 1})

    configs = {file.path for file in files if file.language is None}
    assert configs == {"Dockerfile", "main.tf", "k8s/web.yaml"}


def test_a_charts_templates_and_a_playbook_come_before_their_lesser_files() -> None:
    entries = tree(
        *(f"src/s{n}.py" for n in range(20)),
        "deploy/shop/Chart.yaml",
        "deploy/shop/templates/web.yaml",
        "web/templates/form.yaml",  # not a chart's
        "roles/web/tasks/main.yml",
        "site.yml",
    )
    files = choose_code_files(entries, {"Python": 1})

    configs = {file.path for file in files if file.language is None}
    assert configs == {"deploy/shop/templates/web.yaml", "site.yml"}


def test_unread_languages_are_those_with_files_nobody_checked() -> None:
    entries = tree("a.rb", "b.rb", "c.go", "infra/main.tf", "Dockerfile", "vendor/x.php")
    languages = {"Ruby": 4_000, "Go": 2_000, "HCL": 2_000, "Dockerfile": 2_000}

    assert unread_languages(entries, languages, {"a.rb", "c.go", "Dockerfile"}) == ["HCL", "Ruby"]
    everything = {"a.rb", "b.rb", "c.go", "infra/main.tf", "Dockerfile"}
    assert unread_languages(entries, languages, everything) == []


def test_a_file_too_large_to_read_is_unread_and_an_almost_empty_one_is_not() -> None:
    entries = [*tree("big.rb", size=90_000), *tree("pkg/__init__.py", size=4)]
    assert unread_languages(entries, {"Ruby": 90_000, "Python": 4}, set()) == ["Ruby"]


def test_code_github_counts_in_files_we_do_not_recognise_is_unread() -> None:
    """A script without an ending: only GitHub's count of bytes tells it's there."""
    entries = tree("run.sh", "bin/deploy")
    assert unread_languages(entries, {"Shell": 4_000}, {"run.sh"}) == ["Shell"]
