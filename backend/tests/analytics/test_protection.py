"""Small-group protection rules (M15.3, institutions.md §4), on their own."""

from app.analytics.protection import against_parts, protect_row, visible


def test_counts_under_ten_are_hidden_zero_included() -> None:
    assert [visible(n) for n in (0, 1, 9, 10, 250)] == [None, None, None, 10, 250]


def test_a_lone_hidden_cell_takes_the_smallest_visible_one_with_it() -> None:
    shown, total = protect_row({"a": 30, "b": 12, "c": 3}, 45)
    assert (shown, total) == ({"a": 30, "b": None, "c": None}, 45)


def test_two_hidden_cells_need_nothing_more() -> None:
    assert protect_row({"a": 40, "b": 2, "c": 3}, 45)[0] == {"a": 40, "b": None, "c": None}


def test_without_a_total_there_is_nothing_to_subtract_from() -> None:
    assert protect_row({"a": 30, "b": 4}, None)[0] == {"a": 30, "b": None}


def test_cells_already_hidden_count_as_hidden() -> None:
    assert protect_row({"a": None, "b": 20, "c": 15}, 50)[0] == {"a": None, "b": 20, "c": None}


def test_a_whole_is_hidden_when_it_would_reveal_a_small_part() -> None:
    assert against_parts(11, [10, None]) is None  # 11 - 10 = 1 student in the hidden part
    assert against_parts(25, [10, None]) == 25  # 15 in the hidden part: a group, not a person
    assert against_parts(20, [10, 10]) == 20  # nothing hidden
    assert against_parts(9, [None]) is None  # too small anyway


def test_overlapping_parts_are_treated_as_unsafe() -> None:
    assert against_parts(15, [10, 10]) is None  # someone is in both cohorts
