"""Reads the GitHub repo a user typed (M18.4): `owner/name`, or its address on github.com.

    repo_name("https://github.com/team/shop/tree/main")   # "team/shop"
    repo_name("team/shop/../..")                          # None

The result goes into the address of GitHub requests, so only GitHub's own characters pass:
no slash, `..`, `%`, `@` or other host can get through.
"""

import re

MAX_INPUT = 300
# GitHub's rules: letters, digits and single hyphens between them, at most 39 characters.
_OWNER = r"(?=[^/]{1,39}/)[A-Za-z0-9](?:-?[A-Za-z0-9])*"
_NAME = r"[A-Za-z0-9._-]{1,100}"
_SHORT = re.compile(rf"({_OWNER})/({_NAME})")
_ADDRESS = re.compile(
    rf"(?:https?://)?(?:www\.)?github\.com/({_OWNER})/({_NAME})(?:[/?#]\S*)?", re.IGNORECASE
)


def repo_name(typed: str) -> str | None:
    typed = typed.strip()
    if len(typed) > MAX_INPUT or ".." in typed:
        return None
    found = _SHORT.fullmatch(typed) or _ADDRESS.fullmatch(typed)
    if found is None:
        return None
    owner, name = found.groups()
    name = re.sub(r"\.git$", "", name, flags=re.IGNORECASE)
    return None if name in ("", ".") else f"{owner}/{name}"
