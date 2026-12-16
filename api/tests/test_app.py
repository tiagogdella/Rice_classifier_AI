"""API tests (spec 07). An in-memory fake stands in for Postgres."""

import json
from collections.abc import Iterator
from functools import cache

import cv2
import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import app, get_repository
from db import StoredReport
from generate import PX_PER_MM, build_sample
from norm import INCOMPLETE, MANUAL, TYPES

CLEAN_MANUAL = json.dumps(dict.fromkeys(MANUAL, 0.0))  # what the grader types for a clean sample
client = TestClient(app)


class FakeReports:
    """Same shape as PostgresReports (it has save), but keeps the reports in a list."""

    def __init__(self) -> None:
        self.saved: list[StoredReport] = []

    def save(self, report: StoredReport) -> int:
        self.saved.append(report)
        return len(self.saved)


@pytest.fixture
def fake() -> Iterator[FakeReports]:
    repository = FakeReports()
    app.dependency_overrides[get_repository] = lambda: repository
    yield repository
    app.dependency_overrides.clear()


@cache  # each sample is drawn once and shared by the tests
def sample(seed: int, touch_prob: float) -> tuple[bytes, int]:
    """A synthetic scan as PNG bytes, and its true grain count."""
    img, truth = build_sample(seed=seed, touch_prob=touch_prob)
    return png(img), len(truth["grains"])


def png(img: np.ndarray) -> bytes:
    ok, buffer = cv2.imencode(".png", img)
    assert ok
    return buffer.tobytes()


def post(photos: list[tuple[str, bytes]], manual: str | None = None) -> httpx.Response:
    data = {"px_per_mm": str(PX_PER_MM)}
    if manual is not None:
        data["manual"] = manual
    files = [("photos", (name, content, "image/png")) for name, content in photos]
    return client.post("/reports", data=data, files=files)


def test_two_scans_make_one_stored_report(fake: FakeReports) -> None:
    a, true_a = sample(5001, 0.01)
    b, true_b = sample(5002, 0.01)
    response = post([("a.png", a), ("b.png", b)], CLEAN_MANUAL)
    assert response.status_code == 200
    body = response.json()
    assert abs(body["n_grains"] - (true_a + true_b)) <= 8
    assert len(body["scans"]) == 2
    assert body["type"] in TYPES and body["missing"] == []
    assert body["id"] == 1 and len(fake.saved) == 1


def test_scan_with_touching_grains_is_refused_by_name(fake: FakeReports) -> None:
    good, _ = sample(5001, 0.01)
    touching, _ = sample(5003, 0.15)
    response = post([("good.png", good), ("bad.png", touching)], CLEAN_MANUAL)
    assert response.status_code == 422
    assert "bad.png" in response.json()["detail"]
    assert "good.png" not in response.json()["detail"]
    assert fake.saved == []


def test_file_that_is_not_an_image_is_refused_by_name(fake: FakeReports) -> None:
    good, _ = sample(5001, 0.01)
    response = post([("good.png", good), ("notes.txt", b"not a picture")], CLEAN_MANUAL)
    assert response.status_code == 400
    assert "notes.txt" in response.json()["detail"]
    assert fake.saved == []


def test_without_the_graders_columns_the_report_is_incomplete(fake: FakeReports) -> None:
    good, _ = sample(5001, 0.01)
    body = post([("good.png", good)]).json()
    assert body["type"] == INCOMPLETE
    assert body["missing"] == list(MANUAL)
    assert fake.saved[0].type == INCOMPLETE  # stored like that; the grader completes it later


@pytest.mark.parametrize("manual", ["not json", "[1, 2]", '{"weevils": 1}', '{"damaged": -1}'])
def test_bad_manual_columns_are_refused(fake: FakeReports, manual: str) -> None:
    good, _ = sample(5001, 0.01)
    assert post([("good.png", good)], manual).status_code == 422
    assert fake.saved == []


def test_scan_file_names_are_not_stored(fake: FakeReports) -> None:
    good, _ = sample(5001, 0.01)
    post([("lot-4471-farm-x.png", good)], CLEAN_MANUAL)
    assert "lot-4471" not in repr(fake.saved[0])
