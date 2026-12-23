"""Tests for finding the AI tools a commit message credits (M18.2)."""

import pytest

from app.ingestion.ai_credits import credited_tools


@pytest.mark.parametrize(
    ("line", "tool"),
    [
        ("Co-Authored-By: Claude <noreply@anthropic.com>", "Claude"),
        ("Co-authored-by: Claude Opus 5 <noreply@anthropic.com>", "Claude"),
        ("🤖 Generated with [Claude Code](https://claude.com/claude-code)", "Claude"),
        ("Co-authored-by: Copilot <175728472+Copilot@users.noreply.github.com>", "GitHub Copilot"),
        ("Co-authored-by: Cursor <cursoragent@cursor.com>", "Cursor"),
        ("Made-with: Cursor", "Cursor"),
        ("Generated with ChatGPT.", "ChatGPT / Codex"),
        ("Co-authored-by: Codex <noreply@openai.com>", "ChatGPT / Codex"),
        ("Co-authored-by: gemini-code-assist[bot] <1+g[bot]@users.noreply.github.com>", "Gemini"),
        ("Co-Authored-By: Devin AI <1+devin-ai-integration[bot]@x.com>", "Devin"),
        ("Co-authored-by: aider (gpt-4o) <noreply@aider.chat>", "Aider"),
        ("Co-authored-by: Windsurf <cascade@windsurf.com>", "Windsurf"),
    ],
)
def test_a_tools_own_line_counts(line: str, tool: str) -> None:
    assert credited_tools(f"Add login\n\n{line}\n") == {tool}
    assert credited_tools(f"Add login\r\n\r\n{line}\r\n") == {tool}


@pytest.mark.parametrize(
    "message",
    [
        "Fix the cursor position",
        "Ask claude about this later",
        "Add Gemini and Copilot to the list of tools",
        "Page generated with cursor pagination\n\nMade with cursor pagination",
        "Pair work\n\nCo-authored-by: Claude Dupont <claude.dupont@example.com>",
        "Pair work\n\nCo-authored-by: Devin Smith <devin@example.com>",
        "Created by Claude Dupont",
        "",
    ],
)
def test_the_word_alone_does_not(message: str) -> None:
    assert credited_tools(message) == set()


def test_several_tools() -> None:
    message = "x\n\nCo-authored-by: Cursor <a@cursor.com>\nCo-authored-by: Copilot <c@x.com>"

    assert credited_tools(message) == {"Cursor", "GitHub Copilot"}


def test_only_the_end_of_a_very_long_message_is_read() -> None:
    footer = "\n\nCo-Authored-By: Claude <noreply@anthropic.com>"
    assert credited_tools("a line\n" * 20_000 + footer) == {"Claude"}
    assert credited_tools(footer + "\na line" * 20_000) == set()
