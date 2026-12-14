"""Generate synthetic scans of parboiled polished rice with a ground-truth JSON.

Usage (from api/):
    uv run python generate.py OUT_DIR COUNT TOUCH_PROB [--seed N]

Each sample k is built from seed + k, so the same command always writes the same files.
"""

import argparse
import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from norm import CLASS_MIN_MM, size_label  # the size rule lives in one place: norm.py

# --- Scale -----------------------------------------------------------------------------------
PX_PER_MM = 20.0  # real scans: 600 dpi = 23.6 px/mm; 20 keeps files light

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


# Ranges for the per-sample chances. "default" spreads samples across all Types (mostly decided
# by broken). "near-limit" is good rice (low broken) with rajado and picado/manchado close to
# their Type 1-2 limits: the case where a near-limit warning matters (spec 06).
RATE_RANGES: dict[str, dict[str, tuple[float, float]]] = {
    "default": {
        "broken": (0.02, 0.16),
        "quirera": (0.0, 0.03),
        "rajado": (0.0, 0.04),
        "picado_manchado": (0.0, 0.08),
    },
    "near-limit": {
        "broken": (0.02, 0.055),
        "quirera": (0.0, 0.006),
        "rajado": (0.005, 0.013),
        "picado_manchado": (0.01, 0.026),
    },
}


def sample_rates(rng: np.random.Generator, profile: str = "default") -> Rates:
    # One draw per field, in field order, so "default" samples stay identical to before.
    return Rates(**{name: rng.uniform(*span) for name, span in RATE_RANGES[profile].items()})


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


# --- Placement -------------------------------------------------------------------------------
CLEARANCE_PX = round(0.3 * PX_PER_MM)  # gap between grains in a well-spread sample
MAX_TRIES = 200


@dataclass(frozen=True)
class Placed:
    """A grain with its position: center (cx, cy) in pixels and angle in degrees."""

    grain: GrainSpec
    cx: int
    cy: int
    angle_deg: float
    touches_previous: bool


def fits(
    labels: np.ndarray, grain: GrainSpec, cx: int, cy: int, angle: float, allowed: int
) -> bool:
    """True if the grain (plus clearance) lies inside the image and only meets label `allowed`.

    `labels` holds 0 for background and id + 1 for each placed grain.
    allowed = 0 means "touch nothing"; allowed = k means "may touch grain k - 1 only".
    """
    h, w = labels.shape
    a, b = grain.half_length_px, grain.half_width_px
    r = a + CLEARANCE_PX + 2
    if cx - r < 0 or cy - r < 0 or cx + r >= w or cy + r >= h:
        return False
    window = labels[cy - r : cy + r + 1, cx - r : cx + r + 1]
    body = ellipse_mask(window.shape, r, r, a, b, angle) > 0
    if np.any(window[body] != 0):  # never overlap anything
        return False
    halo = ellipse_mask(window.shape, r, r, a + CLEARANCE_PX, b + CLEARANCE_PX, angle) > 0
    return bool(np.all(np.isin(window[halo], [0, allowed])))


def mark(labels: np.ndarray, p: Placed, label: int) -> None:
    """Record the grain's pixels in the label map, so later grains can avoid it."""
    a, b = p.grain.half_length_px, p.grain.half_width_px
    cv2.ellipse(labels, (p.cx, p.cy), (a, b), p.angle_deg, 0, 360, label, -1)


def place_touching(
    labels: np.ndarray, grain: GrainSpec, prev: Placed, prev_label: int, rng: np.random.Generator
) -> Placed | None:
    """Put the grain side by side with the previous one, sides touching (1 px apart)."""
    t = math.radians(prev.angle_deg)
    for side in rng.permutation([-1, 1]):
        gap = prev.grain.half_width_px + grain.half_width_px + 1
        slide = rng.uniform(-0.3, 0.3) * prev.grain.half_length_px
        cx = round(prev.cx - math.sin(t) * gap * side + math.cos(t) * slide)
        cy = round(prev.cy + math.cos(t) * gap * side + math.sin(t) * slide)
        if fits(labels, grain, cx, cy, prev.angle_deg, allowed=prev_label):
            return Placed(grain, cx, cy, prev.angle_deg, touches_previous=True)
    return None


def place_free(labels: np.ndarray, grain: GrainSpec, rng: np.random.Generator) -> Placed | None:
    """Try random positions and angles until the grain fits with clearance (or give up)."""
    h, w = labels.shape
    for _ in range(MAX_TRIES):
        cx, cy = int(rng.integers(0, w)), int(rng.integers(0, h))
        angle = float(rng.integers(0, 180))
        if fits(labels, grain, cx, cy, angle, allowed=0):
            return Placed(grain, cx, cy, angle, touches_previous=False)
    return None


# --- Sample and ground truth -----------------------------------------------------------------
WIDTH_PX, HEIGHT_PX = 2800, 2000  # 140 x 100 mm at 20 px/mm
N_GRAINS = 260


def build_truth(placed: list[Placed], areas: list[int]) -> tuple[list[dict], dict[str, float]]:
    """The answer key: one record per grain, plus the sample's weight percentages."""
    grains = [
        {
            "id": i,
            "cx": p.cx,
            "cy": p.cy,
            "angle_deg": p.angle_deg,
            "length_mm": round(p.grain.length_mm, 2),
            "width_mm": round(p.grain.width_mm, 2),
            "area_px": area,
            "size": p.grain.size,
            "defect": p.grain.defect,
            "touches_previous": p.touches_previous,
        }
        for i, (p, area) in enumerate(zip(placed, areas, strict=True))
    ]
    total = sum(areas)

    # Weight % from area (ADR 002), with 2 decimals (art. 36 § 6 IV).
    def pct(keep: Callable[[dict], bool]) -> float:
        return round(100 * sum(g["area_px"] for g in grains if keep(g)) / total, 2)

    percent = {
        "broken": pct(lambda g: g["size"] == "broken"),
        "quirera": pct(lambda g: g["size"] == "quirera"),
        "broken_plus_quirera": pct(lambda g: g["size"] in ("broken", "quirera")),
        "rajado": pct(lambda g: g["defect"] == "rajado"),
        "picado_manchado": pct(lambda g: g["defect"] in ("picado", "manchado")),
    }
    return grains, percent


def build_sample(
    seed: int,
    touch_prob: float,
    width_px: int = WIDTH_PX,
    height_px: int = HEIGHT_PX,
    n_grains: int = N_GRAINS,
    profile: str = "default",
) -> tuple[np.ndarray, dict]:
    """Build one image and its ground truth. Pure: same arguments, same result."""
    rng = np.random.default_rng(seed)
    rates = sample_rates(rng, profile)
    img = np.zeros((height_px, width_px, 3), np.uint8)  # black background (ADR 005)
    labels = np.zeros((height_px, width_px), np.int32)
    placed: list[Placed] = []
    areas: list[int] = []

    for _ in range(n_grains):
        grain = make_grain(rng, rates)
        p = None
        if placed and rng.random() < touch_prob:
            p = place_touching(labels, grain, placed[-1], len(placed), rng)
        if p is None:
            p = place_free(labels, grain, rng)
        if p is None:  # image is full
            break
        mark(labels, p, len(placed) + 1)
        areas.append(draw_grain(img, p.grain, p.cx, p.cy, p.angle_deg, rng))
        placed.append(p)

    grains, percent = build_truth(placed, areas)
    truth = {
        "schema_version": 1,
        "seed": seed,
        "px_per_mm": PX_PER_MM,
        "class_min_mm": CLASS_MIN_MM,
        "touch_prob": touch_prob,
        "profile": profile,
        "grains": grains,
        "percent_by_weight": percent,
    }
    return img, truth


# --- Command line: the only part that touches the disk ---------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out_dir", type=Path, help="folder for the PNG + JSON files")
    parser.add_argument("count", type=int, help="number of samples")
    parser.add_argument("touch_prob", type=float, help="chance a grain touches the previous one")
    parser.add_argument("--seed", type=int, default=0, help="sample k uses seed + k")
    parser.add_argument("--profile", choices=sorted(RATE_RANGES), default="default")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for k in range(args.count):
        img, truth = build_sample(args.seed + k, args.touch_prob, profile=args.profile)
        name = f"sample-{k:03d}"
        truth["image"] = f"{name}.png"
        cv2.imwrite(str(args.out_dir / f"{name}.png"), img)
        (args.out_dir / f"{name}.json").write_text(json.dumps(truth, indent=2) + "\n")
        print(f"{name}: {len(truth['grains'])} grains, {truth['percent_by_weight']}")


if __name__ == "__main__":
    main()
