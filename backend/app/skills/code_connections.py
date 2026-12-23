"""Databases named by a connection string (M18.6): `mysql:host=...` (PHP), `jdbc:oracle:...`,
`postgresql://...`. Only the start of the string is read, and only that is ever
shown (code_shown.py).
"""

import re

from app.skills.code_hits import Hit, hits_of
from app.skills.code_text import CodeText

_SKILLS = {
    "mysql": "mysql",
    "mariadb": "mariadb",
    "pgsql": "postgresql",
    "postgres": "postgresql",
    "postgresql": "postgresql",
    "oci": "oracle-database",
    "oracle": "oracle-database",
    "sqlsrv": "sql-server",
    "sqlserver": "sql-server",
    "mssql": "sql-server",
    "sqlite": "sqlite",
    "mongodb": "mongodb",
    "redis": "redis",
    "rediss": "redis",
    "neo4j": "neo4j",
}
_JDBC = r"jdbc:(?P<jdbc>oracle|mysql|mariadb|postgresql|sqlserver|sqlite):"
_IN_STRING = re.compile(
    rf"{_JDBC}|(?P<pdo>mysql|pgsql|sqlsrv|oci):(?:host|dbname|unix_socket|server)="
    # Something follows `://`: a scheme alone may only be compared with.
    r"|(?P<url>postgres|postgresql|mysql|mariadb|mssql|oracle|mongodb|rediss?|neo4j)"
    r"(?:\+\w{1,20})?://(?:[\w$%{<\[:@]|$)",
    re.IGNORECASE,
)
_IN_CONFIG = re.compile(_JDBC, re.IGNORECASE)
_CONFIGS = (".properties", ".xml", ".yml", ".yaml", ".ini", ".cfg", ".toml", ".conf")
_COMPARED = re.compile(
    r"(?:startsWith|starts_with|startswith|HasPrefix|replace|includes|contains)\($", re.IGNORECASE
)


def connections_in(source: CodeText) -> list[Hit]:
    hits: list[Hit] = []
    if source.suffix in _CONFIGS:
        for found in _IN_CONFIG.finditer(source.code):
            hits += hits_of(_SKILLS[found["jdbc"].lower()], [source.line_at(found.start())])
        return hits
    for position, text in source.strings:
        found_here = _IN_STRING.match(text)
        if found_here is None:
            continue
        before = source.code[max(0, position - 40) : position].rstrip("\"'`fF")
        if _COMPARED.search(before):
            continue
        name = found_here["jdbc"] or found_here["pdo"] or found_here["url"]
        hits += hits_of(_SKILLS[name.lower()], [source.line_at(position)])
    return hits
