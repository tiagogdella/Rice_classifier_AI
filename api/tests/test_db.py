"""Repository test against a real Postgres (spec 07). Skipped when DATABASE_URL is not set."""

import os

import psycopg
import pytest

from db import PostgresReports, StoredReport

DATABASE_URL = os.environ.get("DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not DATABASE_URL, reason="needs Postgres: docker compose up -d")


def test_report_is_stored_and_read_back() -> None:
    report = StoredReport(
        sample_weight_g=100.0,
        n_grains=1234,
        measured={"rajado": 0.9},
        manual={"damaged": 0.1},
        type="1",
        near_limit=["rajado"],
        scans=[{"n_grains": 617, "clump_pct": 1.2}],
        protocol_version="test",
    )
    report_id = PostgresReports(DATABASE_URL).save(report)
    with psycopg.connect(DATABASE_URL) as conn:
        row = conn.execute(
            "SELECT n_grains, measured, type, near_limit, confirmed_by FROM reports WHERE id = %s",
            (report_id,),
        ).fetchone()
        conn.execute("DELETE FROM reports WHERE id = %s", (report_id,))  # leave the database clean
    assert row == (1234, {"rajado": 0.9}, "1", ["rajado"], None)
