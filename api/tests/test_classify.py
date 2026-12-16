"""Tests for measuring and labeling grains (spec 05)."""

import cv2
import numpy as np
import pytest

from classify import (
    ClumpedScanError,
    Grain,
    classify,
    draw_debug,
    grade_scans,
    mark_clumps,
    measure,
    report,
    segment,
)
from generate import build_sample
from norm import INCOMPLETE, MANUAL

AMBER = (150, 200, 225)
PX_PER_MM = 20.0


def one_grain(length_mm: float, width_mm: float, angle_deg: float = 0) -> np.ndarray:
    """A black image with one grain drawn in the middle."""
    img = np.zeros((300, 400, 3), np.uint8)
    # cv2.ellipse draws 2 * axis + 1 pixels end to end, so take half a pixel off each axis
    axes = (round(length_mm * PX_PER_MM / 2 - 0.5), round(width_mm * PX_PER_MM / 2 - 0.5))
    cv2.ellipse(img, (200, 150), axes, angle_deg, 0, 360, AMBER, -1)
    return img


# --- Part 1: size ----------------------------------------------------------------------------
@pytest.mark.parametrize("angle_deg", range(0, 180, 15))
def test_length_and_width_within_0_1_mm_at_any_angle(angle_deg: int) -> None:
    [grain] = classify(one_grain(6.0, 1.8, angle_deg), PX_PER_MM)
    assert grain.length_mm == pytest.approx(6.0, abs=0.1)
    assert grain.width_mm == pytest.approx(1.8, abs=0.1)


@pytest.mark.parametrize(
    ("length_mm", "width_mm", "expected"),
    [(6.5, 1.9, "whole"), (3.5, 1.9, "broken"), (2.0, 1.2, "quirera")],
)
def test_drawn_grain_gets_its_size(length_mm: float, width_mm: float, expected: str) -> None:
    [grain] = classify(one_grain(length_mm, width_mm), PX_PER_MM)
    assert grain.size == expected


def test_sizes_match_ground_truth_on_spread_sample() -> None:
    img, truth = build_sample(seed=4, touch_prob=0.01)
    labels = segment(img, truth["px_per_mm"])
    by_label = {g.label: g for g in measure(img, labels, truth["px_per_mm"])}
    clean = [g for g in truth["grains"] if not g["touches_previous"]]
    right = sum(
        by_label[label].size == g["size"]
        for g in clean
        if (label := int(labels[g["cy"], g["cx"]])) in by_label
    )
    assert right / len(clean) >= 0.97  # misses: grains right at 4.50 mm (the edge band)


# --- Part 2: defect and clump ----------------------------------------------------------------
def test_clean_grain_has_no_defect() -> None:
    [grain] = classify(one_grain(6.5, 1.9), PX_PER_MM)
    assert grain.defect == "none"


def test_black_point_is_picado() -> None:
    img = one_grain(6.5, 1.9)
    cv2.circle(img, (215, 152), 3, (25, 25, 25), -1)
    [grain] = classify(img, PX_PER_MM)
    assert grain.defect == "picado_manchado"


def test_dark_end_is_manchado() -> None:
    img = one_grain(6.5, 1.9)
    cv2.circle(img, (250, 150), 12, (60, 110, 150), -1)  # dark yellow-brown at one end
    [grain] = classify(img, PX_PER_MM)
    assert grain.defect == "picado_manchado"


def test_red_line_along_the_grain_is_rajado() -> None:
    img = one_grain(6.5, 1.9)
    cv2.line(img, (160, 151), (240, 151), (140, 170, 215), 2)  # faint red streak (BGR)
    [grain] = classify(img, PX_PER_MM)
    assert grain.defect == "rajado"


def test_picado_broken_grain_counts_in_both_columns() -> None:
    img = one_grain(3.5, 1.9)
    cv2.circle(img, (200, 150), 3, (25, 25, 25), -1)
    [grain] = classify(img, PX_PER_MM)
    assert (grain.size, grain.defect) == ("broken", "picado_manchado")


def test_much_wider_blob_is_a_clump() -> None:
    widths_mm = [1.8, 1.9, 1.8, 2.0, 1.9, 3.7]  # the last: two grains side by side
    grains = [Grain(i, 6.5, w, 2500, "whole", 200, 0, 0, 0) for i, w in enumerate(widths_mm)]
    mark_clumps(grains)
    assert [g.clump for g in grains] == [False] * 5 + [True]


def test_defects_match_ground_truth_on_spread_sample() -> None:
    img, truth = build_sample(seed=4, touch_prob=0.01)
    labels = segment(img, truth["px_per_mm"])
    by_label = {g.label: g for g in classify(img, truth["px_per_mm"])}
    same_column = {"picado": "picado_manchado", "manchado": "picado_manchado"}
    clean = [g for g in truth["grains"] if not g["touches_previous"]]
    right = sum(
        by_label[label].defect == same_column.get(g["defect"], g["defect"])
        for g in clean
        if (label := int(labels[g["cy"], g["cx"]])) in by_label
    )
    assert right / len(clean) >= 0.98


# --- Part 3: report --------------------------------------------------------------------------
NO_MANUAL_DEFECTS = dict.fromkeys(MANUAL, 0.0)  # what the grader types for a clean sample


def grain(size: str = "whole", defect: str = "none", area_px: int = 100) -> Grain:
    return Grain(0, 6.5, 1.9, area_px, size, 200, 0, 0, 0, defect=defect)


def test_percentages_are_by_area() -> None:
    grains = [grain() for _ in range(98)] + [grain("broken", area_px=50) for _ in range(2)]
    result = report(grains, NO_MANUAL_DEFECTS)
    assert result.measured["broken_plus_quirera"] == pytest.approx(100 * 100 / 9900)


def test_columns_follow_size_and_defect_independently() -> None:
    grains = [grain() for _ in range(96)] + [
        grain("broken", "picado_manchado"),  # counts in both columns
        grain("quirera"),
        grain("whole", "rajado"),
        grain("broken"),
    ]
    measured = report(grains, NO_MANUAL_DEFECTS).measured
    assert measured == pytest.approx(
        {"broken_plus_quirera": 3.0, "quirera": 1.0, "rajado": 1.0, "picado_manchado": 1.0}
    )


def test_clumps_are_left_out_and_too_many_ask_for_a_rescan() -> None:
    clump = grain("broken", area_px=1000)
    clump.clump = True
    result = report([grain() for _ in range(90)] + [clump], NO_MANUAL_DEFECTS)
    assert result.measured["broken_plus_quirera"] == 0.0  # the clump's "broken" is not counted
    assert result.clump_pct == pytest.approx(10.0)
    assert result.rescan


def test_without_the_graders_columns_the_report_is_incomplete() -> None:
    assert report([grain() for _ in range(10)], manual={}).grade.type == INCOMPLETE


def test_no_grains_is_incomplete() -> None:
    assert report([], NO_MANUAL_DEFECTS).grade.type == INCOMPLETE


def test_clean_sample_is_type_1() -> None:
    assert report([grain() for _ in range(100)], NO_MANUAL_DEFECTS).grade.type == "1"


def test_report_is_close_to_ground_truth_on_spread_sample() -> None:
    # Tolerances from 30 spread samples (spec 05 results); step 06 measures them properly.
    img, truth = build_sample(seed=4, touch_prob=0.01)
    measured = report(classify(img, truth["px_per_mm"]), NO_MANUAL_DEFECTS).measured
    expected = truth["percent_by_weight"]
    tolerance_pp = {
        "broken_plus_quirera": 2.5,
        "quirera": 0.5,
        "rajado": 0.6,
        "picado_manchado": 1.0,
    }
    for column, tol in tolerance_pp.items():
        assert measured[column] == pytest.approx(expected[column], abs=tol), column


def test_debug_picture_shows_rajado_in_red() -> None:
    img = one_grain(6.5, 1.9)
    cv2.line(img, (160, 151), (240, 151), (140, 170, 215), 2)
    labels = segment(img, PX_PER_MM)
    out = draw_debug(img, labels, classify(img, PX_PER_MM))
    assert (out == (0, 0, 255)).all(axis=2).sum() > 100


# --- Part 4: several scans of one sample -----------------------------------------------------
def test_two_scans_make_one_report_with_all_grains() -> None:
    a, truth_a = build_sample(seed=5001, touch_prob=0.01)
    b, truth_b = build_sample(seed=5002, touch_prob=0.01)
    result, scans = grade_scans([("a.png", a), ("b.png", b)], PX_PER_MM, NO_MANUAL_DEFECTS)
    expected = len(truth_a["grains"]) + len(truth_b["grains"])
    assert abs(result.n_grains - expected) <= 8
    assert len(scans) == 2
    assert sum(s.n_grains for s in scans) >= result.n_grains  # clumps are left out of the report


def test_scan_with_touching_grains_is_refused_by_name() -> None:
    good, _ = build_sample(seed=5001, touch_prob=0.01)
    touching, _ = build_sample(seed=5003, touch_prob=0.15)
    with pytest.raises(ClumpedScanError) as error:
        grade_scans([("good.png", good), ("bad.png", touching)], PX_PER_MM, NO_MANUAL_DEFECTS)
    assert list(error.value.clumped) == ["bad.png"]
    assert "bad.png" in str(error.value)
