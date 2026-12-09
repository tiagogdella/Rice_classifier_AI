"""Tests for grain segmentation (spec 04)."""

import cv2
import numpy as np

from classify import foreground_mask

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
