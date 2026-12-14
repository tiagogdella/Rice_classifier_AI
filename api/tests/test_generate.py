"""Tests for the synthetic sample generator (spec 03)."""

import cv2
import numpy as np
import pytest

from generate import RATE_RANGES, Rates, build_sample, make_grain, sample_rates
from norm import BROKEN_BELOW_MM, QUIRERA_BELOW_MM, size_label

# Small images keep the tests fast.
SMALL = {"width_px": 900, "height_px": 700, "n_grains": 50}


def count_blobs(img: np.ndarray) -> int:
    """Separate bright regions on the black background (label 0 is the background)."""
    foreground = (cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) > 0).astype(np.uint8)
    n_labels, _ = cv2.connectedComponents(foreground, connectivity=8)
    return n_labels - 1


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


# --- Parts 2-4: whole samples ----------------------------------------------------------------
def test_same_seed_gives_identical_sample() -> None:
    img_a, truth_a = build_sample(7, 0.05, **SMALL)
    img_b, truth_b = build_sample(7, 0.05, **SMALL)
    assert truth_a == truth_b
    assert np.array_equal(img_a, img_b)


def test_different_seed_gives_different_sample() -> None:
    img_a, _ = build_sample(7, 0.05, **SMALL)
    img_b, _ = build_sample(8, 0.05, **SMALL)
    assert not np.array_equal(img_a, img_b)


def test_sizes_in_truth_follow_the_rule() -> None:
    _, truth = build_sample(3, 0.0, **SMALL)
    for g in truth["grains"]:
        if g["width_mm"] < QUIRERA_BELOW_MM:
            assert g["size"] == "quirera"
        elif g["length_mm"] >= BROKEN_BELOW_MM:
            assert g["size"] == "whole"
        else:
            assert g["size"] == "broken"


def test_percentages_match_the_grain_areas() -> None:
    _, truth = build_sample(4, 0.0, **SMALL)
    grains = truth["grains"]
    total = sum(g["area_px"] for g in grains)
    broken = sum(g["area_px"] for g in grains if g["size"] == "broken")
    spotted = sum(g["area_px"] for g in grains if g["defect"] in ("picado", "manchado"))
    percent = truth["percent_by_weight"]
    assert percent["broken"] == round(100 * broken / total, 2)
    assert percent["picado_manchado"] == round(100 * spotted / total, 2)


def test_spread_sample_has_one_blob_per_grain() -> None:
    img, truth = build_sample(5, 0.0, **SMALL)
    assert count_blobs(img) == len(truth["grains"])


def test_touching_sample_merges_some_grains() -> None:
    img, truth = build_sample(5, 0.5, **SMALL)
    assert any(g["touches_previous"] for g in truth["grains"])
    assert count_blobs(img) < len(truth["grains"])


def test_every_grain_is_inside_the_image() -> None:
    img, truth = build_sample(6, 0.1, **SMALL)
    h, w = img.shape[:2]
    for g in truth["grains"]:
        assert 0 <= g["cx"] < w and 0 <= g["cy"] < h
    assert not img[0, :].any() and not img[-1, :].any()  # nothing touches the border
    assert not img[:, 0].any() and not img[:, -1].any()


@pytest.mark.parametrize("profile", sorted(RATE_RANGES))
def test_rates_stay_inside_their_profile(profile: str) -> None:
    rng = np.random.default_rng(0)
    for _ in range(50):
        rates = sample_rates(rng, profile)
        for name, (low, high) in RATE_RANGES[profile].items():
            assert low <= getattr(rates, name) <= high


def test_profile_is_recorded_in_the_ground_truth() -> None:
    _, truth = build_sample(seed=1, touch_prob=0.01, profile="near-limit", **SMALL)
    assert truth["profile"] == "near-limit"
