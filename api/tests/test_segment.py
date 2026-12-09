"""Tests for grain segmentation (spec 04)."""

import cv2
import numpy as np
import pytest

from classify import draw_debug, foreground_mask, segment
from generate import build_sample

AMBER = (150, 200, 225)  # parboiled grain color (BGR), as in generate.py


def blank(width_px: int = 400, height_px: int = 300) -> np.ndarray:
    """Black background, like the scanner with the matte black cloth (ADR 005)."""
    return np.zeros((height_px, width_px, 3), np.uint8)


# --- Part 1: grain vs background -------------------------------------------------------------
def test_empty_image_has_no_foreground() -> None:
    assert foreground_mask(blank()).max() == 0


def test_mask_covers_the_grain() -> None:
    img = blank()
    cv2.ellipse(img, (200, 150), (60, 18), 0, 0, 360, AMBER, -1)
    drawn_px = np.count_nonzero(img.any(axis=2))
    mask_px = np.count_nonzero(foreground_mask(img))
    assert abs(mask_px / drawn_px - 1) < 0.05


def test_black_point_inside_grain_is_filled() -> None:
    img = blank()
    cv2.ellipse(img, (200, 150), (65, 18), 0, 0, 360, AMBER, -1)
    cv2.circle(img, (200, 150), 3, (25, 25, 25), -1)  # picado: dark point in the middle
    assert foreground_mask(img)[150, 200] == 255


# --- Part 2: one label per grain -------------------------------------------------------------
def test_empty_image_has_no_grains() -> None:
    assert segment(blank()).max() == 0


@pytest.mark.parametrize("angle_deg", range(0, 180, 15))
def test_long_grain_is_one_grain_at_any_angle(angle_deg: int) -> None:
    img = blank()
    cv2.ellipse(img, (200, 150), (73, 19), angle_deg, 0, 360, AMBER, -1)  # 7.3 x 1.9 mm
    assert segment(img).max() == 1


def test_black_point_inside_grain_does_not_split_it() -> None:
    img = blank()
    cv2.ellipse(img, (200, 150), (65, 18), 0, 0, 360, AMBER, -1)
    cv2.circle(img, (200, 150), 3, (25, 25, 25), -1)
    assert segment(img).max() == 1


def test_quirera_close_to_a_whole_grain_is_found() -> None:
    # Blur joins them with a thin bridge. A threshold per blob would use the big grain's
    # center and the quirera would get no seed (spec 04, decision 2).
    img = blank()
    cv2.ellipse(img, (200, 150), (70, 20), 90, 0, 360, AMBER, -1)  # whole, standing up
    cv2.ellipse(img, (200 + 20 + 6 + 12, 150), (16, 12), 0, 0, 360, AMBER, -1)  # 6 px away
    assert segment(img).max() == 2


def test_grains_touching_end_to_end_are_split() -> None:
    img = blank(500, 300)
    cv2.ellipse(img, (175, 150), (70, 19), 0, 0, 360, AMBER, -1)
    cv2.ellipse(img, (175 + 138, 150), (70, 19), 0, 0, 360, AMBER, -1)  # tips overlap 2 px
    assert segment(img).max() == 2


# --- Part 3: against the step 03 ground truth ------------------------------------------------
Segmented = tuple[np.ndarray, dict, np.ndarray]  # image, ground truth, labels


@pytest.fixture(scope="module")
def spread_sample() -> Segmented:
    """One full-size spread sample (touch probability 0.01), segmented once for all tests."""
    img, truth = build_sample(seed=4, touch_prob=0.01)
    return img, truth, segment(img, truth["px_per_mm"])


def test_grain_count_matches_ground_truth(spread_sample: Segmented) -> None:
    _, truth, labels = spread_sample
    assert abs(int(labels.max()) - len(truth["grains"])) <= 5  # the tech lead's "done" rule


def test_no_grain_is_cut_in_two(spread_sample: Segmented) -> None:
    # Touching grains can merge (fewer labels), but nothing should create extra labels:
    # more labels than grains means a grain was cut in pieces.
    _, truth, labels = spread_sample
    assert labels.max() <= len(truth["grains"])


def test_grains_keep_their_area(spread_sample: Segmented) -> None:
    # Step 05 turns area into weight, so a grain must not lose pixels to the background.
    _, truth, labels = spread_sample
    areas_px = np.bincount(labels.ravel())
    errors = [
        areas_px[labels[g["cy"], g["cx"]]] / g["area_px"] - 1
        for g in truth["grains"]
        if not g["touches_previous"] and labels[g["cy"], g["cx"]] > 0
    ]
    assert len(errors) > 200
    assert np.percentile(np.abs(errors), 95) < 0.05  # 95% of grains within 5%


def test_debug_picture_has_same_size_and_green_contours() -> None:
    img = blank()
    cv2.ellipse(img, (200, 150), (60, 18), 30, 0, 360, AMBER, -1)
    out = draw_debug(img, segment(img))
    assert out.shape == img.shape
    assert (out == (0, 255, 0)).all(axis=2).sum() > 100
