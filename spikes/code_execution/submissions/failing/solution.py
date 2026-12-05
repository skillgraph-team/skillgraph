"""A wrong solution: keeps punctuation, so some tests fail."""


def slugify(text: str) -> str:
    return "-".join(text.lower().split())
