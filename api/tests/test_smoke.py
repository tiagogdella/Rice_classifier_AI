"""Smoke tests: the environment is installed and OpenCV works headless."""

import cv2
import fastapi
import numpy as np
import scipy


def test_main_libraries_import() -> None:
    for module in (cv2, np, scipy, fastapi):
        assert module.__version__


def test_opencv_finds_one_grain_on_black_background() -> None:
    # A black image with one white ellipse: a tiny preview of what segmentation will do.
    image = np.zeros((100, 200), dtype=np.uint8)
    cv2.ellipse(image, (100, 50), (60, 15), 0, 0, 360, 255, -1)

    contours, _ = cv2.findContours(image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    assert len(contours) == 1
