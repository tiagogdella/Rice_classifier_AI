"""The pure core: scanner image -> grains -> Type (specs 04-05)."""

import argparse
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage

from norm import size_label

PX_PER_MM = 20.0  # synthetic samples; a 600 dpi scan is 600 / 25.4 = 23.6 px/mm
PEAK_FRACTION = 0.7  # a seed is any point above 70% of the highest distance near it
PEAK_WINDOW_MM = 1.0  # "near it": about half a grain width, shorter than the way to a neighbor
MIN_PEAK_MM2 = 0.025  # smaller seeds are rounding noise at a grain's tip (10 px at 20 px/mm)
MIN_GRAIN_MM2 = 0.25  # smaller blobs are dust, not rice (the smallest quirera is ~1.1 mm2)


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


def find_seeds(mask: np.ndarray, dist: np.ndarray, px_per_mm: float) -> np.ndarray:
    """One labeled seed (1..N) near the center of each grain, 0 elsewhere."""
    window_px = 2 * round(PEAK_WINDOW_MM * px_per_mm) + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (window_px, window_px))
    local_max = cv2.dilate(dist, kernel)  # highest distance within the window
    peaks = ((dist > PEAK_FRACTION * local_max) & (mask > 0)).astype(np.uint8)

    _, seeds, stats, _ = cv2.connectedComponentsWithStats(peaks)
    min_peak_px = MIN_PEAK_MM2 * px_per_mm**2
    tiny = np.flatnonzero(stats[:, cv2.CC_STAT_AREA] < min_peak_px)
    peaks[np.isin(seeds, tiny)] = 0
    _, seeds = cv2.connectedComponents(peaks)  # renumber 1..N without gaps
    return seeds


def segment(img: np.ndarray, px_per_mm: float = PX_PER_MM) -> np.ndarray:
    """Label image: 0 = background, 1..N = one label per grain (N = labels.max())."""
    mask = foreground_mask(img)
    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)  # pixels to the nearest background
    seeds = find_seeds(mask, dist, px_per_mm)

    # Flood a relief made from the distance, not the photo: grain centers are valleys,
    # so the photo's noise and shading cannot pull grain pixels into the background.
    relief = (255 - 255 * dist / max(float(dist.max()), 1.0)).astype(np.uint8)
    markers = seeds + 1  # 1 = sure background, 2..N+1 = sure grain
    markers[(mask > 0) & (seeds == 0)] = 0  # 0 = unknown: watershed decides
    markers = cv2.watershed(cv2.cvtColor(relief, cv2.COLOR_GRAY2BGR), markers)
    labels = markers - 1  # -1 (the lines between regions) becomes -2
    labels[labels < 0] = 0

    # The lines are 1 px wide and would shave ~7% off each grain: give them back.
    gap = (mask > 0) & (labels == 0)
    labels[gap] = ndimage.grey_dilation(labels, size=(3, 3))[gap]
    return labels


@dataclass
class Grain:
    label: int  # its number in the label image
    length_mm: float
    width_mm: float
    area_px: int
    size: str  # whole | broken | quirera


def measure(labels: np.ndarray, px_per_mm: float) -> list[Grain]:
    """Length and width from the smallest rotated rectangle around each grain."""
    grains = []
    min_area_px = MIN_GRAIN_MM2 * px_per_mm**2
    for i, box in enumerate(ndimage.find_objects(labels), start=1):
        if box is None:
            continue
        grain = (labels[box] == i).astype(np.uint8)
        area_px = int(grain.sum())
        if area_px < min_area_px:
            continue
        contours, _ = cv2.findContours(grain, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        _, (w_px, h_px), _ = cv2.minAreaRect(max(contours, key=cv2.contourArea))
        length_mm, width_mm = max(w_px, h_px) / px_per_mm, min(w_px, h_px) / px_per_mm
        grains.append(Grain(i, length_mm, width_mm, area_px, size_label(length_mm, width_mm)))
    return grains


def draw_debug(img: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """Copy of the image with each grain's contour in green and the count on top."""
    out = img.copy()
    for i, box in enumerate(ndimage.find_objects(labels), start=1):
        if box is None:
            continue
        grain = (labels[box] == i).astype(np.uint8)
        offset = (box[1].start, box[0].start)  # (x, y) of the box in the full image
        contours, _ = cv2.findContours(
            grain, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE, offset=offset
        )
        cv2.drawContours(out, contours, -1, (0, 255, 0), 1)
    text = f"{labels.max()} grains"
    cv2.putText(out, text, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Segment one image and save a debug picture.")
    parser.add_argument("image", type=Path, help="scanner or synthetic image")
    parser.add_argument("debug", type=Path, help="where to save the picture with contours")
    parser.add_argument("--px-per-mm", type=float, default=PX_PER_MM)
    args = parser.parse_args()

    img = cv2.imread(str(args.image))
    if img is None:
        raise SystemExit(f"cannot read {args.image}")
    labels = segment(img, args.px_per_mm)
    cv2.imwrite(str(args.debug), draw_debug(img, labels))
    print(f"{labels.max()} grains -> {args.debug}")


if __name__ == "__main__":
    main()
