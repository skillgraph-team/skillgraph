"""The programming languages whose files we read (M18.2), by file ending, with GitHub's names
for them. ".h" and ".m" depend on the repo: see code_files.py."""

LANGUAGES = {
    **dict.fromkeys((".py",), "Python"),
    **dict.fromkeys((".js", ".jsx", ".mjs", ".cjs"), "JavaScript"),
    **dict.fromkeys((".ts", ".tsx", ".mts", ".cts"), "TypeScript"),
    **dict.fromkeys((".c",), "C"),
    **dict.fromkeys((".cpp", ".cc", ".cxx", ".hpp", ".hh", ".ino"), "C++"),
    **dict.fromkeys((".sh", ".bash"), "Shell"),
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".java": "Java",
    ".kt": "Kotlin",
    ".php": "PHP",
    ".cs": "C#",
    ".dart": "Dart",
    ".go": "Go",
    ".rb": "Ruby",
    ".rs": "Rust",
    ".swift": "Swift",
    ".scala": "Scala",
    ".r": "R",
    ".sql": "SQL",
    ".ps1": "PowerShell",
}
