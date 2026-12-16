"""HTTP layer (spec 07): POST /reports. Only HTTP: read files, call the core, store, answer."""

import json
import os
from dataclasses import asdict
from typing import Annotated

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile

from classify import ClumpedScanError, grade_scans
from db import PostgresReports, ReportRepository, StoredReport
from norm import MANUAL

PROTOCOL_VERSION = "07-flatbed-v1"  # change it when the scan protocol or the rules change

app = FastAPI(title="Rice Classifier AI")


def get_repository() -> ReportRepository:
    """The real database. The tests swap it for a fake (app.dependency_overrides)."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set: run with uv run --env-file .env")
    return PostgresReports(database_url)


def decode_image(name: str, data: bytes) -> np.ndarray:
    """File bytes -> BGR image, or 400 naming the file."""
    img = None
    if data:  # cv2.imdecode crashes on an empty buffer instead of returning None
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, f"{name} is not an image")
    return img


def parse_manual(text: str | None) -> dict[str, float]:
    """The grader's columns as JSON, e.g. {"damaged": 0.1}. Empty -> {} (Type INCOMPLETE)."""
    if not text:
        return {}
    try:
        values = json.loads(text)
    except json.JSONDecodeError as error:
        raise HTTPException(422, 'manual must be JSON, e.g. {"damaged": 0.1}') from error
    if not isinstance(values, dict):
        raise HTTPException(422, 'manual must be a JSON object, e.g. {"damaged": 0.1}')
    unknown = sorted(set(values) - set(MANUAL))
    if unknown:
        raise HTTPException(422, f"unknown manual columns {unknown}; expected some of {MANUAL}")
    for key, value in values.items():
        if isinstance(value, bool) or not isinstance(value, int | float) or value < 0:
            raise HTTPException(422, f"manual {key} must be a number >= 0")
    return {key: float(value) for key, value in values.items()}


@app.post("/reports")
def create_report(  # plain def: FastAPI runs it in a thread, so grading doesn't block the server
    photos: Annotated[list[UploadFile], File(description="All the scans of one sample")],
    px_per_mm: Annotated[float, Form(gt=0, description="Scan resolution: dpi / 25.4")],
    repository: Annotated[ReportRepository, Depends(get_repository)],
    sample_weight_g: Annotated[float | None, Form(gt=0)] = None,
    manual: Annotated[str | None, Form(description='Grader\'s %, e.g. {"damaged": 0.1}')] = None,
) -> dict:
    manual_pct = parse_manual(manual)  # check the cheap things before the slow grading
    scans = []
    for number, photo in enumerate(photos, start=1):
        name = photo.filename or f"photo {number}"  # used in messages only, never stored
        scans.append((name, decode_image(name, photo.file.read())))
    try:
        result, summaries = grade_scans(scans, px_per_mm, manual_pct)
    except ClumpedScanError as error:
        raise HTTPException(422, str(error)) from error  # nothing stored
    stored = StoredReport(
        sample_weight_g=sample_weight_g,
        n_grains=result.n_grains,
        measured=result.measured,
        manual=result.manual,
        type=result.grade.type,
        near_limit=list(result.grade.near_limit),
        scans=[asdict(s) for s in summaries],  # grains and clump % per scan, no names
        protocol_version=PROTOCOL_VERSION,
    )
    report_id = repository.save(stored)
    return {"id": report_id, **asdict(stored), "missing": list(result.grade.missing)}
