"""Tests for the synthetic sample generator (spec 03)."""

import numpy as np
import pytest

from generate import Rates, make_grain, size_label


# --- Part 1: the size rule and grain specs ---------------------------------------------------
@pytest.mark.parametrize(
    ("length_mm", "width_mm", "expected"),
    [
        (6.80, 1.90, "whole"),
        (4.50, 1.90, "whole"),  # exactly 3/4 of 6.00 mm is whole ("igual ou superior")
        (4.45, 1.90, "broken"),
        (3.00, 1.60, "broken"),  # 1.60 wide is retained on the 1.60 mm sieve
        (2.00, 1.55, "quirera"),  # narrower than the hole: passes the sieve
    ],
)
def test_size_label_follows_the_norm(length_mm: float, width_mm: float, expected: str) -> None:
    assert size_label(length_mm, width_mm) == expected


def test_grain_labels_match_their_drawn_size() -> None:
    rng = np.random.default_rng(0)
    rates = Rates(broken=0.3, quirera=0.2, rajado=0.1, picado_manchado=0.1)
    for _ in range(2000):
        grain = make_grain(rng, rates)
        assert grain.size == size_label(grain.length_mm, grain.width_mm)


def test_quirera_never_has_a_defect() -> None:
    rng = np.random.default_rng(1)
    rates = Rates(broken=0.0, quirera=1.0, rajado=0.5, picado_manchado=0.5)
    grains = [make_grain(rng, rates) for _ in range(500)]
    assert all(g.size == "quirera" and g.defect == "none" for g in grains)
