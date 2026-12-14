# ADR 006 - Report the Type as measured, warn near limits

- Status: Accepted
- Date: 2026-12-14
- Replaces: ADR 003 (when in doubt, drop one Type)

## Context
ADR 003 added a safety margin to every measured % before reading the table, so a sample near a
limit got the worse Type. The step 06 eval showed what that costs: on a held-out set, the right
Type went from 29/30 to 24/30, and it bought no safety (0 dangerous reports with or without the
margin). The user, who will use the system every day, wants the report to be **honest about
what it found**. A Type that the code silently pushed down teaches the grader to distrust it.

## Decision
- The report gives the measured % and the Type **exactly as measured** (no margin).
- Each measured column has an **uncertainty** (`UNCERTAINTY_PP`, from the eval's p95
  under-measurement). If measured + uncertainty would cross the limit of the reported Type, the
  report shows a **near-limit warning** that names the column. The grader confirms by hand.
- Missing data still gives **INCOMPLETE**, never an assumed 0% (unchanged).
- The grader always reviews and signs the report (unchanged).
- The eval counts **dangerous reports** (Type better than the truth) and splits them into
  **warned** (with a near-limit warning) and **silent** (no warning). A **silent** dangerous
  report fails the build.

## Consequences
- The report matches what was measured, and the Type is right more often.
- Safety moves from the code to the grader: a warned sample needs a look. If warnings become
  too frequent, the grader will ignore them, so the eval also counts how many photos are warned.
- The uncertainty values must be measured well (a big enough calibration set); a value that is
  too small turns dangerous reports into silent ones.
