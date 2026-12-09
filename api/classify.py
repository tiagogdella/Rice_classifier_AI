"""The pure core: scanner image -> grains -> Type. This step: segmentation (spec 04)."""

import cv2
import numpy as np

PX_PER_MM = 20.0  # synthetic samples; a 600 dpi scan is 600 / 25.4 = 23.6 px/mm


def foreground_mask(img: np.ndarray) -> np.ndarray:
    """Grain pixels = 255, background = 0, with holes (picado points, stains) filled."""
    gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8), iterations=2)
    # Draw only the outer contour of each blob, filled: whatever was inside becomes grain.
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    mask = np.zeros_like(binary)
    cv2.drawContours(mask, contours, -1, 255, thickness=cv2.FILLED)
    return mask
