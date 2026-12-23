"""Finds the AI tools a commit message credits (M18.2, D-048). Information only: it never
changes a skill's status.

    credited_tools("Add login\n\nCo-Authored-By: Claude <noreply@anthropic.com>")  # {"Claude"}

Only the lines the tools add themselves count: a trailer (`Co-Authored-By: ...`) or a
"Generated with ..." line. The word alone doesn't ("fix the cursor", "thanks Claude"), and
neither does a co-author who shares a tool's first name (Claude, Devin): those need the
tool's email address or its full name.
"""

import re

MAX_MESSAGE_CHARS = 10_000
"""Only the end of a longer message is read: the tools add their lines there."""

# Each pattern stays on one line: with `\s` or `\W` a message of blank lines took minutes.
_TRAILER = re.compile(
    r"^[ \t]*(?:co-authored-by|assisted-by|generated-by|made-with)[ \t]*:[ \t]*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
_FOOTER = re.compile(
    r"^[^\w\n]*(?:generated|made|created|written|built) (?:with|by|using)[ \t]+(.+)$",
    re.IGNORECASE | re.MULTILINE,
)
_END = r"(?=\s*(?:$|[\[\](){}<.,;:!]))"
"""The tool's name must be the whole name: not "Cursor pagination"."""

_CLAUDE = r"claude[ -](?:code|opus|sonnet|haiku|fable|ai|\d)"
_IN_TRAILER = {
    "Claude": rf"^{_CLAUDE}|^claude$|@anthropic\.com",
    "GitHub Copilot": rf"^(?:github )?copilot{_END}|^copilot-swe-agent",
    "Cursor": rf"^cursor(?: ?agent)?{_END}|@cursor\.(?:com|sh)",
    "ChatGPT / Codex": rf"^(?:openai )?(?:chatgpt|codex){_END}|^chatgpt-|@openai\.com",
    "Gemini": rf"^(?:google )?gemini(?: cli| code assist)?{_END}|^gemini-(?:code|cli|\d)",
    "Devin": r"^devin[ -]ai|@devin\.ai|@cognition\.(?:ai|com)",
    "Aider": rf"^aider{_END}|@aider\.chat",
    "Windsurf": rf"^(?:windsurf|codeium){_END}|@(?:windsurf|codeium)\.com",
}
_IN_FOOTER = {
    "Claude": rf"^{_CLAUDE}|^claude\W*$|^claude\W+https?:",
    "GitHub Copilot": rf"^(?:github )?copilot{_END}",
    "Cursor": rf"^cursor(?: ai)?{_END}",
    "ChatGPT / Codex": rf"^(?:openai )?(?:chatgpt|codex)(?: cli)?{_END}",
    "Gemini": rf"^(?:google )?gemini(?: cli| code assist)?{_END}",
    "Devin": r"^devin(?: ai\b|\W+https?:)",
    "Aider": rf"^aider{_END}",
    "Windsurf": rf"^windsurf{_END}",
}


def credited_tools(message: str) -> set[str]:
    message = message[-MAX_MESSAGE_CHARS:]
    trailers = _TRAILER.findall(message)
    footers = [line.lstrip("[*_` ") for line in _FOOTER.findall(message)]
    return _named(trailers, _IN_TRAILER) | _named(footers, _IN_FOOTER)


def _named(lines: list[str], tools: dict[str, str]) -> set[str]:
    return {
        tool
        for tool, pattern in tools.items()
        if any(re.search(pattern, line.strip(), re.IGNORECASE) for line in lines)
    }
