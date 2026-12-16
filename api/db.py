"""Repository (spec 07): stores reports in Postgres. Knows SQL, not HTTP or images."""

from dataclasses import dataclass
from typing import Protocol

import psycopg
from psycopg.types.json import Jsonb


@dataclass(frozen=True)
class StoredReport:
    """What we keep for each sample. Scan file names are NOT here (they may name a lot)."""

    sample_weight_g: float | None
    n_grains: int
    measured: dict[str, float]  # % by weight from the scans (source: measured)
    manual: dict[str, float]  # % typed in by the grader (source: manual)
    type: str  # "1".."5", "Out of Type" or "INCOMPLETE"
    near_limit: list[str]  # columns the grader should check (ADR 006)
    scans: list[dict]  # per scan: grains and clump %
    protocol_version: str


class ReportRepository(Protocol):
    """Anything that can save a report: Postgres in production, a list in the tests."""

    def save(self, report: StoredReport) -> int: ...


class PostgresReports:
    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    def save(self, report: StoredReport) -> int:
        """Insert one report and return its id. One short connection per report."""
        with psycopg.connect(self.database_url) as conn:  # commits when the block ends
            row = conn.execute(
                """
                INSERT INTO reports (sample_weight_g, n_grains, measured, manual, type,
                                     near_limit, scans, protocol_version)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    report.sample_weight_g,
                    report.n_grains,
                    Jsonb(report.measured),
                    Jsonb(report.manual),
                    report.type,
                    report.near_limit,
                    Jsonb(report.scans),
                    report.protocol_version,
                ),
            ).fetchone()
        assert row is not None  # RETURNING always gives one row
        return int(row[0])
