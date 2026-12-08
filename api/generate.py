"""Generate synthetic scans of parboiled polished rice with a ground-truth JSON.

Usage (from api/):
    uv run python generate.py OUT_DIR COUNT TOUCH_PROB [--seed N]

Each sample k is built from seed + k, so the same command always writes the same files.
"""

import math
from dataclasses import dataclass

import cv2
import numpy as np

# --- Scale and norm rules (spec 01) ---------------------------------------------------------
PX_PER_MM = 20.0  # real scans: 600 dpi = 23.6 px/mm; 20 keeps files light
CLASS_MIN_MM = 6.0  # longo fino
BROKEN_BELOW_MM = 0.75 * CLASS_MIN_MM  # 4.50 mm: shorter than this is broken
QUIRERA_BELOW_MM = 1.60  # narrower than the 1.60 mm sieve hole is quirera

# --- Size ranges in mm (provisional: check on real scans) ------------------------------------
WHOLE_LENGTH_MM = (6.0, 7.4)
BROKEN_LENGTH_MM = (2.0, 4.49)
EDGE_LENGTH_MM = (4.2, 4.8)  # around the 4.50 mm boundary
EDGE_SHARE = 0.10  # share of whole/broken grains drawn in the edge band
GRAIN_WIDTH_MM = (1.7, 2.1)  # whole grains and edge band
BROKEN_WIDTH_MM = (1.6, 2.1)
QUIRERA_LENGTH_MM = (1.6, 2.5)
QUIRERA_WIDTH_MM = (0.9, 1.5)


@dataclass(frozen=True)
class Rates:
    """Per-sample chances, by grain count, used only to spread samples across Types."""

    broken: float
    quirera: float
    rajado: float
    picado_manchado: float


@dataclass(frozen=True)
class GrainSpec:
    """One grain before placement: its two labels and its drawn half-axes in pixels."""

    size: str  # whole | broken | quirera
    defect: str  # none | rajado | picado | manchado
    half_length_px: int
    half_width_px: int

    @property
    def length_mm(self) -> float:
        return 2 * self.half_length_px / PX_PER_MM

    @property
    def width_mm(self) -> float:
        return 2 * self.half_width_px / PX_PER_MM


def sample_rates(rng: np.random.Generator) -> Rates:
    return Rates(
        broken=rng.uniform(0.02, 0.16),
        quirera=rng.uniform(0.0, 0.03),
        rajado=rng.uniform(0.0, 0.04),
        picado_manchado=rng.uniform(0.0, 0.08),
    )


def size_label(length_mm: float, width_mm: float) -> str:
    """The norm's size rule (spec 01): sieve first, then the 3/4 length rule."""
    if width_mm < QUIRERA_BELOW_MM:
        return "quirera"
    if length_mm >= BROKEN_BELOW_MM:
        return "whole"
    return "broken"


def pick_defect(rng: np.random.Generator, rates: Rates) -> str:
    roll = rng.random()
    if roll < rates.rajado:
        return "rajado"
    if roll < rates.rajado + rates.picado_manchado:
        return "picado" if rng.random() < 0.5 else "manchado"
    return "none"


def make_grain(rng: np.random.Generator, rates: Rates) -> GrainSpec:
    roll = rng.random()
    if roll < rates.quirera:
        length_mm, width_mm = rng.uniform(*QUIRERA_LENGTH_MM), rng.uniform(*QUIRERA_WIDTH_MM)
    elif rng.random() < EDGE_SHARE:
        length_mm, width_mm = rng.uniform(*EDGE_LENGTH_MM), rng.uniform(*GRAIN_WIDTH_MM)
    elif roll < rates.quirera + rates.broken:
        length_mm, width_mm = rng.uniform(*BROKEN_LENGTH_MM), rng.uniform(*BROKEN_WIDTH_MM)
    else:
        length_mm, width_mm = rng.uniform(*WHOLE_LENGTH_MM), rng.uniform(*GRAIN_WIDTH_MM)

    # Round to whole pixels FIRST, then label from the drawn size: the truth matches the image.
    half_length_px = round(length_mm * PX_PER_MM / 2)
    half_width_px = round(width_mm * PX_PER_MM / 2)
    size = size_label(2 * half_length_px / PX_PER_MM, 2 * half_width_px / PX_PER_MM)

    # Quirera is sieved out before defects are checked (art. 36 § 2): no defect label.
    defect = "none" if size == "quirera" else pick_defect(rng, rates)
    return GrainSpec(size, defect, half_length_px, half_width_px)


# --- Drawing ---------------------------------------------------------------------------------
AMBER_BGR = np.array([150.0, 200.0, 225.0])  # parboiled: amber, translucent
RAJADO_RED_BGR = np.array([90.0, 110.0, 200.0])  # muted red
RAJADO_STRENGTH = (0.25, 0.5)  # per grain: 0 = invisible, 1 = solid line (grader: "very subtle")
BLACK_POINT_BGR = (25, 25, 25)
STAIN_BGR = np.array([30.0, 75.0, 120.0])  # dark yellow-brown


def ellipse_mask(
    shape: tuple[int, int], cx: int, cy: int, a: int, b: int, angle: float
) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    cv2.ellipse(mask, (cx, cy), (a, b), angle, 0, 360, 255, -1)
    return mask


def draw_grain(
    img: np.ndarray, grain: GrainSpec, cx: int, cy: int, angle_deg: float, rng: np.random.Generator
) -> int:
    """Paint one grain (body + defect) centered at (cx, cy). Returns its area in pixels."""
    a, b = grain.half_length_px, grain.half_width_px
    # Work in a small window (ROI) around the grain instead of the whole image: much faster.
    r = a + 2
    x0, y0 = cx - r, cy - r
    roi = img[y0 : cy + r + 1, x0 : cx + r + 1]
    lx, ly = cx - x0, cy - y0  # grain center inside the window
    mask = ellipse_mask(roi.shape[:2], lx, ly, a, b, angle_deg)
    ys, xs = np.nonzero(mask)

    # Body: lighter in the middle, darker at the edge. Rotate coordinates WITH the grain:
    # u runs along the length, v across the width (the guide's "if it goes wrong" note).
    t = math.radians(angle_deg)
    ux, uy = math.cos(t), math.sin(t)
    u = ((xs - lx) * ux + (ys - ly) * uy) / a
    v = (-(xs - lx) * uy + (ys - ly) * ux) / b
    shade = (1.0 - 0.25 * np.clip(np.hypot(u, v), 0, 1))[:, None]
    color = AMBER_BGR * rng.uniform(0.9, 1.05)
    noise = rng.normal(0, 4, (len(xs), 3))
    roi[ys, xs] = np.clip(color * shade + noise, 0, 255).astype(np.uint8)

    def along(d: float, w: float = 0.0) -> tuple[int, int]:
        """Point at distance d along the length and w across the width, from the center."""
        return round(lx + ux * d - uy * w), round(ly + uy * d + ux * w)

    inside = mask > 0
    if grain.defect == "rajado":  # subtle red streak along the length + faint red tint
        roi[inside] = (roi[inside] * np.array([0.96, 0.97, 1.0])).astype(np.uint8)
        streak = np.zeros(mask.shape, np.float32)  # 0..1: how much red each pixel gets
        w = rng.uniform(-0.35, 0.35) * b
        thickness = max(1, round(0.1 * PX_PER_MM))
        cv2.line(streak, along(-0.7 * a, w), along(0.7 * a, w), 1.0, thickness)
        streak = cv2.GaussianBlur(streak, (0, 0), 0.05 * PX_PER_MM)  # soft edges
        alpha = (streak * inside * rng.uniform(*RAJADO_STRENGTH))[..., None]
        roi[:] = (roi * (1 - alpha) + RAJADO_RED_BGR * alpha).astype(np.uint8)
    elif grain.defect == "picado":  # 1 small black point, sometimes 2
        for _ in range(1 if rng.random() < 0.75 else 2):
            radius = max(2, round(rng.uniform(0.2, 0.3) * PX_PER_MM / 2))
            center = along(rng.uniform(-0.6, 0.6) * a, rng.uniform(-0.3, 0.3) * b)
            cv2.circle(roi, center, radius, BLACK_POINT_BGR, -1)
    elif grain.defect == "manchado":  # dark yellow-brown at one end (base / germ)
        end = along(rng.choice([-1, 1]) * rng.uniform(0.6, 0.8) * a)
        spot = np.zeros_like(mask)
        cv2.circle(spot, end, round(b * rng.uniform(0.6, 0.9)), 255, -1)
        sel = (spot > 0) & inside
        roi[sel] = (roi[sel] * 0.55 + STAIN_BGR * 0.45).astype(np.uint8)

    return len(xs)
