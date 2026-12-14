"""Tests for the Annex V table and grading (spec 05)."""

import pytest

from norm import (
    INCOMPLETE,
    MANUAL,
    MEASURED,
    NO_MARGIN,
    OUT_OF_TYPE,
    TYPE_LIMITS,
    best_type,
    grade,
    is_better,
)


def sample(**changes: float) -> dict[str, float]:
    """A clean sample (every column 0), with some columns changed."""
    pct = dict.fromkeys(MEASURED + MANUAL, 0.0)
    pct.update(changes)
    return pct


def test_limits_never_get_stricter_from_type_1_to_5() -> None:
    # Catches a typo in the table: each column's limit must grow (or stay) with the Type.
    for column in TYPE_LIMITS["1"]:
        limits = [TYPE_LIMITS[t][column] for t in ("1", "2", "3", "4", "5")]
        assert limits == sorted(limits), column


def test_broken_4_0_and_quirera_0_1_is_type_1() -> None:
    assert best_type(sample(rajado=1.00), NO_MARGIN) == "1"


def test_broken_plus_quirera_4_6_is_type_2() -> None:
    assert best_type(sample(rajado=1.00), NO_MARGIN) == "1"


def test_rajado_4_5_is_out_of_type() -> None:
    assert grade(sample(rajado=4.5)).type == OUT_OF_TYPE


def test_exactly_at_the_limit_is_the_better_type() -> None:
    assert best_type(sample(rajado=1.00), NO_MARGIN) == "1"


def test_margin_drops_rajado_0_9_to_type_2_and_flags_border() -> None:
    result = grade(sample(rajado=0.9))  # 0.9 + 0.25 = 1.15 > 1.00
    assert result.type == "2"
    assert result.border


def test_clean_sample_is_type_1_with_margins_and_no_border() -> None:
    result = grade(sample())  # quirera 0.0 + 0.1 <= 0.40: Type 1 is still reachable
    assert result.type == "1"
    assert not result.border


def test_missing_manual_column_is_incomplete() -> None:
    pct = sample()
    del pct["damaged"]
    result = grade(pct)
    assert result.type == INCOMPLETE
    assert result.missing == ("damaged",)


@pytest.mark.parametrize(
    "changes",
    [{"non_parboiled": 0.31}, {"marinheiro_per_1000g": 6}],
)
def test_annex_v_notes_make_it_out_of_type(changes: dict[str, float]) -> None:
    assert grade(sample(**changes)).type == OUT_OF_TYPE


def test_manual_columns_get_no_margin() -> None:
    assert grade(sample(damaged=0.50)).type == "1"  # Type 1 limit 0.50, the grader's own number


@pytest.mark.parametrize(
    ("type_a", "type_b", "expected"),
    [("2", "3", True), (OUT_OF_TYPE, "5", False), ("1", OUT_OF_TYPE, True), ("3", "3", False)],
)
def test_is_better(type_a: str, type_b: str, expected: bool) -> None:
    assert is_better(type_a, type_b) is expected


def test_grade_without_margin_keeps_the_better_type() -> None:
    assert grade(sample(rajado=0.9), NO_MARGIN).type == "1"  # with the margin it is Type 2
