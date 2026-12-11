"""Small-group protection for institution figures (M15.3, D-026, institutions.md §4).

A table is rows (a skill) of cells (a status, or matched / to strengthen / missing), each
a count of students, plus a row total. Three rules, in order:

1. **Minimum group:** a count below `MIN_GROUP` (10), zero included, is hidden (None).
2. **Against combining filters** (`against_parts`, for the institution-wide view): a
   count is hidden when subtracting the visible counts of the cohorts it's made of would
   leave a small group (1 to 9), or a negative one (a student in two cohorts), since
   that would reveal what the cohorts hide.
3. **Against subtraction within a row** (`protect_row`): if exactly one cell is hidden
   while the total shows, the smallest visible cell is hidden too, so total minus the
   others never gives the hidden one. A hidden total hides nothing more: with no total
   there's nothing to subtract from.
"""

from collections.abc import Mapping, Sequence

MIN_GROUP = 10

Counts = Mapping[str, int]
Shown = dict[str, int | None]


def visible(count: int) -> int | None:
    return count if count >= MIN_GROUP else None


def protect_row(cells: Mapping[str, int | None], total: int | None) -> tuple[Shown, int | None]:
    """`cells` may already be partly hidden (None), e.g. by `against_parts`."""
    shown: Shown = {
        name: None if count is None else visible(count) for name, count in cells.items()
    }
    hidden = [name for name, value in shown.items() if value is None]
    if total is not None and len(hidden) == 1:
        others = [(value, name) for name, value in shown.items() if value is not None]
        if others:
            shown[min(others)[1]] = None
    return shown, total


def against_parts(whole: int, parts: Sequence[int | None]) -> int | None:
    """`whole` if it's safe to show next to `parts` (the same count in each cohort, None
    where the cohort hides it), else None."""
    if whole < MIN_GROUP:
        return None
    residual = whole - sum(p for p in parts if p is not None)
    if residual < 0 or 0 < residual < MIN_GROUP:
        return None
    return whole
