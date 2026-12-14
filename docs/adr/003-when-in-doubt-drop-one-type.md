# ADR 003 - When in doubt, drop one Type

- Status: **Superseded** by [ADR 006](006-report-as-measured-warn-near-limits.md) (2026-12-14)
- Date: 2026-12-04

## Context
A report with a **better** Type than the truth can make the mill buy or sell rice at the wrong
price or label it wrongly. A report with a worse Type only costs a second look by the grader.
The two errors do not cost the same.

## Decision
- Every uncertainty margin pushes the result **down**: if a measured % is within its error margin
  of a Type limit, the report uses the worse Type.
- Missing data gives **INCOMPLETE**, never an assumed 0%.
- The grader always reviews and signs the report.
- The eval counts **dangerous reports** (predicted Type better than the truth); any dangerous
  report fails the CI build.

## Consequences
- Some samples get a Type one step worse than the truth; the grader corrects them.
- We trade a little accuracy for safety, and measure both in the eval.
