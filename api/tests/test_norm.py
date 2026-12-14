"""Tests for the Annex V table and grading (specs 05-06, ADR 006)."""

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


# --- The table -------------------------------------------------------------------------------
def test_limits_never_get_stricter_from_type_1_to_5() -> None:
    # Catches a typo in the table: each column's limit must grow (or stay) with the Type.
    for column in TYPE_LIMITS["1"]:
        limits = [TYPE_LIMITS[t][column] for t in ("1", "2", "3", "4", "5")]
        assert limits == sorted(limits), column


def test_broken_4_0_and_quirera_0_1_is_type_1() -> None:
    assert best_type(sample(broken_plus_quirera=4.1, quirera=0.1), NO_MARGIN) == "1"


def test_broken_plus_quirera_4_6_is_type_2() -> None:
    assert best_type(sample(broken_plus_quirera=4.6), NO_MARGIN) == "2"


def test_rajado_4_5_is_out_of_type() -> None:
    assert grade(sample(rajado=4.5)).type == OUT_OF_TYPE


def test_exactly_at_the_limit_is_the_better_type() -> None:
    assert best_type(sample(rajado=1.00), NO_MARGIN) == "1"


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


@pytest.mark.parametrize(
    ("type_a", "type_b", "expected"),
    [("2", "3", True), (OUT_OF_TYPE, "5", False), ("1", OUT_OF_TYPE, True), ("3", "3", False)],
)
def test_is_better(type_a: str, type_b: str, expected: bool) -> None:
    assert is_better(type_a, type_b) is expected


# --- Honest Type, near-limit warning (ADR 006) -----------------------------------------------
# These tests pass their own uncertainty, so recalibrating UNCERTAINTY_PP never breaks them.
def test_type_is_as_measured_with_a_warning_near_the_limit() -> None:
    result = grade(sample(rajado=0.9), {"rajado": 0.25})  # 0.9 + 0.25 = 1.15 > the 1.00 limit
    assert result.type == "1"  # not pushed down
    assert result.near_limit == ("rajado",)


def test_far_from_the_limit_has_no_warning() -> None:
    result = grade(sample(rajado=0.5), {"rajado": 0.25})
    assert result.type == "1"
    assert result.near_limit == ()


def test_warning_uses_the_limit_of_the_reported_type() -> None:
    result = grade(sample(broken_plus_quirera=6.8), {"broken_plus_quirera": 0.5})  # 7.3 > 7.00
    assert (result.type, result.near_limit) == ("2", ("broken_plus_quirera",))


def test_manual_columns_never_warn() -> None:
    result = grade(sample(damaged=0.50), {"damaged": 0.25})  # at its limit, but typed in
    assert result.near_limit == ()


def test_out_of_type_has_no_warning() -> None:
    assert grade(sample(rajado=4.5)).near_limit == ()
