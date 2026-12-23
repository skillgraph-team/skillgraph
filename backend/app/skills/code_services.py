"""Databases and cloud services a file names in a call or a setting (M18.6), where the
import only shows the library: `options.UseNpgsql(...)`, `boto3.client("s3")`,
`create_engine("postgresql://...")`, `resource "aws_s3_bucket"`.

Two tables: `_CALLS` for what a method's name says, `_NAMED` for what the string given to a
call says. Terraform resources are read the same way, by the start of their type.
"""

import re

from app.skills.code_hits import Hit, hits_of, matches
from app.skills.code_text import CodeText

_CALLS: dict[str, tuple[tuple[re.Pattern[str], str], ...]] = {
    ".cs": (  # Entity Framework Core
        (re.compile(r"\.UseSqlServer\("), "sql-server"),
        (re.compile(r"\.UseNpgsql\("), "postgresql"),
        (re.compile(r"\.UseMySQL\(", re.IGNORECASE), "mysql"),
        (re.compile(r"\.UseSqlite\("), "sqlite"),
        (re.compile(r"\.UseOracle\("), "oracle-database"),
        (re.compile(r"\.UseMongoDB\("), "mongodb"),
    ),
}

_DATABASES = (
    ("postgres", "postgresql"),
    ("pgx", "postgresql"),
    ("pg", "postgresql"),
    ("mysql", "mysql"),
    ("mariadb", "mariadb"),
    ("sqlite", "sqlite"),
    ("mssql", "sql-server"),
    ("sqlserver", "sql-server"),
    ("oracle", "oracle-database"),
)
_AWS = (("s3", "s3"), ("ec2", "ec2"), ("lambda", "aws-lambda"))
_DJANGO = tuple(
    # SQLite is what Django writes itself: it stays there in any settings file.
    (f"django.db.backends.{name}", skill)
    for name, skill in _DATABASES
    if skill != "sqlite"
)

_NAMED: dict[str, tuple[tuple[re.Pattern[str], tuple[tuple[str, str], ...]], ...]] = {
    ".py": (
        (re.compile(r"\bboto3\.(?:client|resource)\(\s{0,50}[\"']"), _AWS),
        (re.compile(r"\bcreate_(?:async_)?engine\(\s{0,50}f?[\"']"), _DATABASES),
        (re.compile(r"[\"']\s{0,5}:\s{0,5}[\"']"), _DJANGO),  # 'ENGINE': '...'
    ),
    ".go": ((re.compile(r"\bsqlx?\.(?:Open|Connect)\(\s{0,50}\""), _DATABASES),),
}
_JS_DIALECT = re.compile(r"\b(?:dialect|client)\s{0,5}:\s{0,5}[\"']")
_JS_ORMS = frozenset({"sequelize", "knex", "typeorm", "drizzle-kit"})

_RESOURCE = re.compile(r"^(resource|data)[ \t]+\"", re.MULTILINE)
_TERRAFORM = re.compile(r"^(?:resource|module|data)[ \t]+\"", re.MULTILINE)
_PROVIDERS = (
    ("aws_", "aws"),
    ("google_", "gcp"),
    ("azurerm_", "azure"),
    ("kubernetes_", "kubernetes"),
    ("helm_release", "helm"),
    ("docker_", "docker"),
    ("snowflake_", "snowflake"),
    ("mongodbatlas_", "mongodb"),
)
_SERVICES = (
    ("aws_s3_", "s3"),
    ("aws_instance", "ec2"),
    ("aws_ec2_", "ec2"),
    ("aws_launch_template", "ec2"),
    ("aws_spot_instance", "ec2"),
    ("aws_lambda_", "aws-lambda"),
    ("aws_eks_", "kubernetes"),
    ("aws_msk_", "kafka"),
    ("google_bigquery_", "bigquery"),
    ("google_container_cluster", "kubernetes"),
    ("google_container_node_pool", "kubernetes"),
    ("google_redis_", "redis"),
    ("google_cloudfunctions", "serverless"),
    ("azurerm_kubernetes_", "kubernetes"),
    ("azurerm_linux_function_app", "serverless"),
    ("azurerm_windows_function_app", "serverless"),
    ("azurerm_function_app", "serverless"),
    ("azurerm_postgresql_", "postgresql"),
    ("azurerm_mysql_", "mysql"),
    ("azurerm_mssql_", "sql-server"),
    ("azurerm_redis_", "redis"),
)
"""What one resource type clearly is. `aws_db_instance` can be any database: left out."""


def services_in(source: CodeText, packages: set[str]) -> list[Hit]:
    if source.suffix == ".tf":
        return _terraform(source)
    hits: list[Hit] = []
    for pattern, skill_id in _CALLS.get(source.suffix, ()):
        hits += hits_of(skill_id, matches(source, pattern))
    for pattern, names in _NAMED.get(source.suffix, ()):
        hits += _named(source, pattern, names)
    if packages & _JS_ORMS:
        hits += _named(source, _JS_DIALECT, _DATABASES)
    return hits


def _named(
    source: CodeText, pattern: re.Pattern[str], names: tuple[tuple[str, str], ...]
) -> list[Hit]:
    """The skill of each string that follows the pattern, by how it starts."""
    hits: list[Hit] = []
    for m in pattern.finditer(source.code):
        # The string is blanked in `code`; the end of the match is where it starts.
        given = source.text[m.end() : m.end() + 60].lower()
        skill_id = next((s for start, s in names if given.startswith(start)), None)
        if skill_id:
            hits += hits_of(skill_id, [source.line_at(m.end())])
    return hits


def _terraform(source: CodeText) -> list[Hit]:
    hits = hits_of("terraform", matches(source, _TERRAFORM))
    for m in _RESOURCE.finditer(source.code):
        kind = source.text[m.end() : m.end() + 80]
        line = [source.line_at(m.end())]
        # `data` only looks something up; the provider is used all the same.
        tables = (_PROVIDERS, _SERVICES) if m.group(1) == "resource" else (_PROVIDERS,)
        for table in tables:
            skill_id = next((s for start, s in table if kind.startswith(start)), None)
            if skill_id:
                hits += hits_of(skill_id, line)
    return hits
