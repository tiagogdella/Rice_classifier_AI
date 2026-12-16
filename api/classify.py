"""The pure core: scanner image -> grains -> Type (specs 04-05)."""

import argparse
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage

from norm import Grade, grade, size_label

PX_PER_MM = 20.0  # synthetic samples; a 600 dpi scan is 600 / 25.4 = 23.6 px/mm
PEAK_FRACTION = 0.7  # a seed is any point above 70% of the highest distance near it
PEAK_WINDOW_MM = 1.0  # "near it": about half a grain width, shorter than the way to a neighbor
MIN_PEAK_MM2 = 0.025  # smaller seeds are rounding noise at a grain's tip (10 px at 20 px/mm)
MIN_GRAIN_MM2 = 0.25  # smaller blobs are dust, not rice (the smallest quirera is ~1.1 mm2)


# Color rules, relative to the grain or the sample (so the scanner light does not change them).
CORE_BORDER_MM = 0.15  # the border of every grain is darker: read color only inside it
STAIN_BELOW = 0.80  # stain pixel: darker than 80% of the grain's brightness
STAIN_MIN_SHARE = 0.02  # manchado: stain on more than 2% of the core
BLACK_BELOW = 0.35  # black pixel: darker than 35% of the grain's brightness
BLACK_MIN_SHARE = 0.002  # picado: black point on more than 0.2% of the core
RED_ABOVE = 15  # red pixel: (R - G) more than 15 above the sample's median grain pixel
RAJADO_MIN_SHARE = 0.05  # rajado: red streak on more than 5% of the core
CLUMP_WIDTH_RATIO = 1.45  # wider than 1.45 x the median width: grains side by side
CLUMP_MAX_PCT = 5.0  # more clump area than this: ask to spread the grains and scan again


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
    brightness: float  # median gray of the core
    stain_share: float  # share of the core darker than STAIN_BELOW x brightness
    black_share: float  # share of the core darker than BLACK_BELOW x brightness
    red_share: float  # share of the core redder than the sample by RED_ABOVE
    defect: str = "none"  # none | rajado | picado_manchado
    clump: bool = False  # grains side by side: left out of the percentages


def measure(img: np.ndarray, labels: np.ndarray, px_per_mm: float) -> list[Grain]:
    """Size from the smallest rotated rectangle; color from the core of each grain."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    redness = img[..., 2].astype(np.int16) - img[..., 1]  # R - G: high on a red streak
    sample_red = float(np.median(redness[labels > 0]))  # most grains are good
    border_px = round(CORE_BORDER_MM * px_per_mm)
    kernel = np.ones((2 * border_px + 1, 2 * border_px + 1), np.uint8)
    min_area_px = MIN_GRAIN_MM2 * px_per_mm**2

    grains = []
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

        core = cv2.erode(grain, kernel) > 0
        if core.sum() < 20:  # tiny grain: use all of it
            core = grain > 0
        g = gray[box][core]
        brightness = float(np.median(g))
        grains.append(
            Grain(
                label=i,
                length_mm=length_mm,
                width_mm=width_mm,
                area_px=area_px,
                size=size_label(length_mm, width_mm),
                brightness=brightness,
                stain_share=float((g < STAIN_BELOW * brightness).mean()),
                black_share=float((g < BLACK_BELOW * brightness).mean()),
                red_share=float((redness[box][core] > sample_red + RED_ABOVE).mean()),
            )
        )
    return grains


def defect_label(grain: Grain) -> str:
    """One defect per grain, the most severe wins: rajado > picado/manchado (art. 36)."""
    if grain.red_share > RAJADO_MIN_SHARE:
        return "rajado"
    if grain.black_share > BLACK_MIN_SHARE or grain.stain_share > STAIN_MIN_SHARE:
        return "picado_manchado"
    return "none"


def mark_clumps(grains: list[Grain]) -> None:
    """Flag blobs much wider than the sample's median grain: grains lying side by side."""
    if not grains:
        return
    median_width_mm = float(np.median([g.width_mm for g in grains]))
    for g in grains:
        g.clump = g.width_mm > CLUMP_WIDTH_RATIO * median_width_mm


def label_grains(img: np.ndarray, labels: np.ndarray, px_per_mm: float) -> list[Grain]:
    """Measure the grains of one label image and give each a defect label and a clump flag."""
    grains = measure(img, labels, px_per_mm)
    for g in grains:
        g.defect = defect_label(g)
    mark_clumps(grains)
    return grains


def classify(img: np.ndarray, px_per_mm: float = PX_PER_MM) -> list[Grain]:
    """One scan -> its grains, each with a size label, a defect label and a clump flag."""
    return label_grains(img, segment(img, px_per_mm), px_per_mm)


@dataclass
class Report:
    n_grains: int  # grains used for the percentages (clumps left out)
    measured: dict[str, float]  # % by weight from the scans (source: measured)
    manual: dict[str, float]  # % typed in by the grader (source: manual)
    grade: Grade
    clump_pct: float  # share of the area in clumps, left out of the percentages
    rescan: bool  # too many clumps: spread the grains and scan again


def clump_share_pct(grains: list[Grain]) -> float:
    """Share of the grain area that is in clumps (grains side by side), in %."""
    all_px = sum(g.area_px for g in grains)
    return 100 * sum(g.area_px for g in grains if g.clump) / all_px if all_px else 0.0


def report(grains: list[Grain], manual: dict[str, float]) -> Report:
    """All the grains of one sample (all its scans) -> % by weight -> Type (area = weight)."""
    clean = [g for g in grains if not g.clump]
    clean_px = sum(g.area_px for g in clean)

    def pct(rows: list[Grain]) -> float:
        return 100 * sum(g.area_px for g in rows) / clean_px

    measured = {}
    if clean_px:  # no grains: no measured columns, so the grade is INCOMPLETE
        measured = {
            "broken_plus_quirera": pct([g for g in clean if g.size != "whole"]),
            "quirera": pct([g for g in clean if g.size == "quirera"]),
            "rajado": pct([g for g in clean if g.defect == "rajado"]),
            "picado_manchado": pct([g for g in clean if g.defect == "picado_manchado"]),
        }
    clump_pct = clump_share_pct(grains)
    return Report(
        n_grains=len(clean),
        measured=measured,
        manual=dict(manual),
        grade=grade({**manual, **measured}),
        clump_pct=clump_pct,
        rescan=clump_pct > CLUMP_MAX_PCT,
    )


@dataclass
class ScanSummary:
    n_grains: int
    clump_pct: float


class ClumpedScanError(Exception):
    """One or more scans have too many grains side by side: they must be spread and rescanned."""

    def __init__(self, clumped: dict[str, float]) -> None:
        self.clumped = clumped  # scan name -> % of its area in clumps
        names = ", ".join(f"{name} ({pct:.1f}%)" for name, pct in clumped.items())
        super().__init__(f"too many grains side by side in {names}: spread them and scan again")


def grade_scans(
    scans: list[tuple[str, np.ndarray]], px_per_mm: float, manual: dict[str, float]
) -> tuple[Report, list[ScanSummary]]:
    """All the scans of one sample -> one report. The grains are joined, then graded once.

    Raises ClumpedScanError naming every scan whose clumps exceed CLUMP_MAX_PCT.
    """
    grains: list[Grain] = []
    summaries: list[ScanSummary] = []
    clumped: dict[str, float] = {}
    for name, img in scans:
        scan_grains = classify(img, px_per_mm)
        clump_pct = clump_share_pct(scan_grains)
        if clump_pct > CLUMP_MAX_PCT:
            clumped[name] = clump_pct
        summaries.append(ScanSummary(len(scan_grains), clump_pct))
        grains += scan_grains
    if clumped:
        raise ClumpedScanError(clumped)
    return report(grains, manual), summaries


DEFECT_BGR = {"none": (0, 255, 0), "rajado": (0, 0, 255), "picado_manchado": (255, 0, 0)}
CLUMP_BGR = (0, 255, 255)  # yellow


def draw_debug(
    img: np.ndarray, labels: np.ndarray, grains: list[Grain] | None = None
) -> np.ndarray:
    """Contours colored by defect (green none, red rajado, blue picado/manchado, yellow clump).

    Whole grains get a thin line, broken and quirera a thick one.
    """
    style = {
        g.label: (CLUMP_BGR if g.clump else DEFECT_BGR[g.defect], 1 if g.size == "whole" else 3)
        for g in grains or []
    }
    out = img.copy()
    for i, box in enumerate(ndimage.find_objects(labels), start=1):
        if box is None:
            continue
        grain = (labels[box] == i).astype(np.uint8)
        offset = (box[1].start, box[0].start)  # (x, y) of the box in the full image
        contours, _ = cv2.findContours(
            grain, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE, offset=offset
        )
        color, thickness = style.get(i, (DEFECT_BGR["none"], 1))
        cv2.drawContours(out, contours, -1, color, thickness)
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
    grains = label_grains(img, labels, args.px_per_mm)
    cv2.imwrite(str(args.debug), draw_debug(img, labels, grains))

    result = report(grains, manual={})  # one scan, no grader input: the Type stays INCOMPLETE
    print(f"{result.n_grains} grains, {result.clump_pct:.1f}% of the area in clumps")
    for column, value in result.measured.items():
        print(f"  {column:20s} {value:5.2f} %")
    print(f"debug picture -> {args.debug}")


if __name__ == "__main__":
    main()
