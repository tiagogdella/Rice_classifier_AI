"""Eval (spec 06): grade every synthetic photo in a folder and compare it with its ground truth.

Exits with code 1 if any accepted photo got a report BETTER than the rice (a dangerous report).
Usage (from api/):  uv run python -m eval.evaluate eval/synthetic/spread [--no-margin]
"""

import argparse
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from classify import classify, report
from norm import MANUAL, MARGIN_PP, MEASURED, NO_MARGIN, best_type, grade, is_better

NO_MANUAL_DEFECTS = dict.fromkeys(MANUAL, 0.0)  # synthetic rice has none, by construction


@dataclass
class Row:
    photo: str
    true_type: str
    predicted_type: str
    refused: bool  # too many clumps: the API would ask for a new scan, so no report
    error_pp: dict[str, float]  # measured - truth, per column
    seconds: float

    @property
    def dangerous(self) -> bool:
        return not self.refused and is_better(self.predicted_type, self.true_type)


def evaluate_photo(path: Path, margin_pp: dict[str, float]) -> Row:
    truth = json.loads(path.with_suffix(".json").read_text())
    true_pct = {k: truth["percent_by_weight"][k] for k in MEASURED}

    start = time.perf_counter()
    result = report(classify(cv2.imread(str(path)), truth["px_per_mm"]), NO_MANUAL_DEFECTS)
    predicted = grade({**NO_MANUAL_DEFECTS, **result.measured}, margin_pp)
    seconds = time.perf_counter() - start

    return Row(
        photo=path.name,
        true_type=best_type({**NO_MANUAL_DEFECTS, **true_pct}, NO_MARGIN),
        predicted_type=predicted.type,
        refused=result.rescan,
        error_pp={k: result.measured[k] - true_pct[k] for k in MEASURED},
        seconds=seconds,
    )


def suggested_margin(under_pp: float) -> float:
    """Round up to the next 0.05 pp (spec 06)."""
    return math.ceil(round(under_pp / 0.05, 6)) * 0.05


def print_summary(rows: list[Row]) -> None:
    for r in rows:
        if r.dangerous:
            print(f"DANGEROUS {r.photo}: report Type {r.predicted_type}, rice Type {r.true_type}")
    right = sum(r.predicted_type == r.true_type for r in rows)
    print(
        f"photos: {len(rows)}  right Type: {right}  dangerous: {sum(r.dangerous for r in rows)}"
        f"  refused: {sum(r.refused for r in rows)}"
        f"  time per photo: {np.mean([r.seconds for r in rows]):.2f} s"
    )
    print(f"{'column':20s} {'mean |err|':>10s} {'p95 |err|':>10s} {'p95 under':>10s}  margin")
    for k in MEASURED:
        errors = np.array([r.error_pp[k] for r in rows])
        under = np.percentile(np.maximum(0, -errors), 95)  # how much we measure too LOW
        print(
            f"{k:20s} {np.abs(errors).mean():10.2f} {np.percentile(np.abs(errors), 95):10.2f}"
            f" {under:10.2f} {suggested_margin(under):7.2f}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the classifier on synthetic photos.")
    parser.add_argument("folder", type=Path, help="folder with sample-NNN.png + .json")
    parser.add_argument("--no-margin", action="store_true", help="grade without the margin")
    args = parser.parse_args()

    margin_pp = NO_MARGIN if args.no_margin else MARGIN_PP
    rows = [evaluate_photo(p, margin_pp) for p in sorted(args.folder.glob("*.png"))]
    if not rows:
        print(f"no photos in {args.folder}")
        return 2
    print_summary(rows)
    return 1 if any(r.dangerous for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
