"""Whether a line looks like a person's name: the certificate reader and the CV finder both
skip such lines, so "Ruby Chen" or "Sam Example" never becomes a skill or a title."""

import re

_NAME_WORD = re.compile(r"[A-ZÀ-Ý][\w'’.-]*")


def looks_like_a_name(line: str) -> bool:
    """Two to four capitalised words, nothing else ("Sam Example", "Marie-Claire Dupont")."""
    words = line.split()
    return 2 <= len(words) <= 4 and all(_NAME_WORD.fullmatch(w) for w in words)
