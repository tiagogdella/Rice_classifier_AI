"""IN MAPA 6/2009, Annex V (parboiled polished rice): the law as data (spec 05).

This module knows millimeters and percentages only: no images, no OpenCV.
The pipeline measures; this judges.
"""

from dataclasses import dataclass

# --- Size (Annex I, art. 2; spec 01) ---------------------------------------------------------
CLASS_MIN_MM = 6.00  # longo fino (grader, 2026-12-04)
BROKEN_BELOW_MM = 0.75 * CLASS_MIN_MM  # 4.50 mm: shorter than 3/4 of the class minimum is broken
QUIRERA_BELOW_MM = 1.60  # passes the 1.60 mm round-hole sieve: modeled as narrower than 1.60


def size_label(length_mm: float, width_mm: float) -> str:
    """Sieve first, then the 3/4 length rule: quirera, broken or whole."""
    if width_mm < QUIRERA_BELOW_MM:
        return "quirera"
    if length_mm >= BROKEN_BELOW_MM:
        return "whole"
    return "broken"


# --- Type (Annex V) --------------------------------------------------------------------------

# Annex V, max % by weight per Type. Copied from the official table (spec 01), comma -> dot.
TYPE_LIMITS: dict[str, dict[str, float]] = {
    "1": {"foreign_matter": 0.05, "moldy_fermented": 0.20, "non_gelatinized": 20.00,
          "damaged": 0.50, "rajado": 1.00, "picado_manchado": 1.75,
          "broken_plus_quirera": 4.50, "quirera": 0.40},
    "2": {"foreign_matter": 0.10, "moldy_fermented": 0.40, "non_gelatinized": 25.00,
          "damaged": 1.00, "rajado": 1.50, "picado_manchado": 3.00,
          "broken_plus_quirera": 7.00, "quirera": 0.50},
    "3": {"foreign_matter": 0.15, "moldy_fermented": 0.60, "non_gelatinized": 35.00,
          "damaged": 1.50, "rajado": 2.00, "picado_manchado": 4.50,
          "broken_plus_quirera": 9.00, "quirera": 0.75},
    "4": {"foreign_matter": 0.20, "moldy_fermented": 0.80, "non_gelatinized": 45.00,
          "damaged": 2.00, "rajado": 3.00, "picado_manchado": 6.00,
          "broken_plus_quirera": 11.00, "quirera": 1.00},
    "5": {"foreign_matter": 0.25, "moldy_fermented": 1.00, "non_gelatinized": 55.00,
          "damaged": 3.00, "rajado": 4.00, "picado_manchado": 8.00,
          "broken_plus_quirera": 15.00, "quirera": 1.25},
}  # fmt: skip

# Annex V notes: each one alone makes the sample Out of Type.
NON_PARBOILED_MAX_PCT = 0.30
MARINHEIRO_MAX_PER_1000G = 5

MEASURED = ("rajado", "picado_manchado", "broken_plus_quirera", "quirera")  # from the photo
MANUAL = (
    "foreign_matter",
    "moldy_fermented",
    "non_gelatinized",
    "damaged",
    "non_parboiled",
    "marinheiro_per_1000g",
)  # typed in by the grader

# Measurement uncertainty (percentage points) of each measured column: how much the photo can
# read too LOW. Used only to warn, never to change the Type (ADR 006). Values = p95
# under-measurement on 200 synthetic spread photos (seeds 2000-2199), rounded up to 0.05 (spec 06).
# Synthetic only: recalibrate with real scans graded by the grader.
UNCERTAINTY_PP = {
    "broken_plus_quirera": 0.05,
    "quirera": 0.10,
    "rajado": 0.05,
    "picado_manchado": 0.25,
}

OUT_OF_TYPE = "Out of Type"
INCOMPLETE = "INCOMPLETE"
NO_MARGIN: dict[str, float] = {}
TYPES = ("1", "2", "3", "4", "5", OUT_OF_TYPE)  # best to worst


@dataclass(frozen=True)
class Grade:
    type: str  # "1".."5", OUT_OF_TYPE or INCOMPLETE, exactly as measured
    near_limit: tuple[str, ...] = ()  # columns that could cross this Type's limit: grader checks
    missing: tuple[str, ...] = ()


def is_better(type_a: str, type_b: str) -> bool:
    """True if type_a is a better grade than type_b (Type 1 is the best)."""
    return TYPES.index(type_a) < TYPES.index(type_b)


def best_type(pct: dict[str, float], margin_pp: dict[str, float]) -> str:
    """The best Type whose every column is within its limit (the norm says "max", so <=)."""
    if pct["non_parboiled"] > NON_PARBOILED_MAX_PCT:
        return OUT_OF_TYPE
    if pct["marinheiro_per_1000g"] > MARINHEIRO_MAX_PER_1000G:
        return OUT_OF_TYPE
    for type_, limits in TYPE_LIMITS.items():
        # round: 0.9 + 0.25 must be 1.15, not 1.1500000000000001
        if all(round(pct[k] + margin_pp.get(k, 0.0), 6) <= limit for k, limit in limits.items()):
            return type_
    return OUT_OF_TYPE


def grade(pct: dict[str, float], uncertainty_pp: dict[str, float] = UNCERTAINTY_PP) -> Grade:
    """The Type as measured, plus the measured columns that sit too close to its limit."""
    missing = tuple(k for k in MEASURED + MANUAL if k not in pct)
    if missing:
        return Grade(INCOMPLETE, missing=missing)  # never assume 0%
    type_ = best_type(pct, NO_MARGIN)
    if type_ == OUT_OF_TYPE:
        return Grade(type_)  # already the worst: nothing to warn about
    limits = TYPE_LIMITS[type_]
    near = tuple(k for k in MEASURED if round(pct[k] + uncertainty_pp.get(k, 0.0), 6) > limits[k])
    return Grade(type_, near_limit=near)
