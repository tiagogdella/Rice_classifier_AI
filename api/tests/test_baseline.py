"""Tests for the LLM baseline's answer parsing (spec 06). No network calls."""

import json

import pytest

from eval.baseline import PROMPT, parse_answer

COLUMNS = {"broken_plus_quirera": 5.5, "quirera": 0.2, "rajado": 1, "picado_manchado": 2}


def test_answer_gives_the_four_measured_columns() -> None:
    assert parse_answer(json.dumps({"grains": 250, **COLUMNS})) == {
        "rajado": 1.0,
        "picado_manchado": 2.0,
        "broken_plus_quirera": 5.5,
        "quirera": 0.2,
    }


def test_answer_without_a_column_is_rejected() -> None:
    with pytest.raises(ValueError, match="quirera"):
        parse_answer(json.dumps({k: v for k, v in COLUMNS.items() if k != "quirera"}))


def test_answer_that_is_not_json_is_rejected() -> None:
    with pytest.raises(ValueError):
        parse_answer("About 5% of the grains are broken.")


def test_prompt_fills_in_the_scale() -> None:
    assert "20.0 pixels per millimeter" in PROMPT.format(px_per_mm=20.0)
