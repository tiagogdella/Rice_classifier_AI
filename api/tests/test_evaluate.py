"""Tests for the eval's own logic (spec 06)."""

import pytest

from eval.evaluate import Row, suggested_uncertainty
from norm import OUT_OF_TYPE


def row(predicted: str, true: str, refused: bool = False, warned: bool = False) -> Row:
    return Row("sample-000.png", true, predicted, refused, warned, error_pp={}, seconds=0.0)


def test_better_type_than_the_rice_is_dangerous() -> None:
    assert row(predicted="2", true="3").dangerous


def test_worse_type_than_the_rice_is_safe() -> None:
    assert not row(predicted=OUT_OF_TYPE, true="5").dangerous


def test_refused_photo_is_never_dangerous() -> None:
    assert not row(predicted="1", true="3", refused=True).dangerous


def test_dangerous_without_a_warning_is_silent() -> None:
    assert row(predicted="2", true="3").silent


def test_dangerous_with_a_warning_is_not_silent() -> None:
    result = row(predicted="2", true="3", warned=True)
    assert result.dangerous and not result.silent


@pytest.mark.parametrize(("under_pp", "expected_pp"), [(0.0, 0.0), (0.23, 0.25), (0.25, 0.25)])
def test_uncertainty_rounds_up_to_0_05(under_pp: float, expected_pp: float) -> None:
    assert suggested_uncertainty(under_pp) == pytest.approx(expected_pp)
