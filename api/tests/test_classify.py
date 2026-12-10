"""Tests for measuring and labeling grains (spec 05)."""

import cv2
import numpy as np
import pytest

from classify import measure, segment
from generate import build_sample

AMBER = (150, 200, 225)
PX_PER_MM = 20.0


def one_grain(length_mm: float, width_mm: float, angle_deg: float = 0) -> np.ndarray:
    """A black image with one grain drawn in the middle."""
    img = np.zeros((300, 400, 3), np.uint8)
    # cv2.ellipse draws 2 * axis + 1 pixels end to end, so take half a pixel off each axis
    axes = (round(length_mm * PX_PER_MM / 2 - 0.5), round(width_mm * PX_PER_MM / 2 - 0.5))
    cv2.ellipse(img, (200, 150), axes, angle_deg, 0, 360, AMBER, -1)
    return img


# --- Part 1: size ----------------------------------------------------------------------------
@pytest.mark.parametrize("angle_deg", range(0, 180, 15))
def test_length_and_width_within_0_1_mm_at_any_angle(angle_deg: int) -> None:
    [grain] = measure(segment(one_grain(6.0, 1.8, angle_deg)), PX_PER_MM)
    assert grain.length_mm == pytest.approx(6.0, abs=0.1)
    assert grain.width_mm == pytest.approx(1.8, abs=0.1)


@pytest.mark.parametrize(
    ("length_mm", "width_mm", "expected"),
    [(6.5, 1.9, "whole"), (3.5, 1.9, "broken"), (2.0, 1.2, "quirera")],
)
def test_drawn_grain_gets_its_size(length_mm: float, width_mm: float, expected: str) -> None:
    [grain] = measure(segment(one_grain(length_mm, width_mm)), PX_PER_MM)
    assert grain.size == expected


def test_sizes_match_ground_truth_on_spread_sample() -> None:
    img, truth = build_sample(seed=4, touch_prob=0.01)
    labels = segment(img, truth["px_per_mm"])
    by_label = {g.label: g for g in measure(labels, truth["px_per_mm"])}
    clean = [g for g in truth["grains"] if not g["touches_previous"]]
    right = sum(
        by_label[label].size == g["size"]
        for g in clean
        if (label := int(labels[g["cy"], g["cx"]])) in by_label
    )
    assert right / len(clean) >= 0.97  # misses: grains right at 4.50 mm (the edge band)
