# ADR 004 - Law and mill policy as separate data

- Status: Accepted
- Date: 2026-12-04

## Context
Two rule sets judge the same measurements:
- the **law** (IN 6/2009, Annex V): Type 1 to 5 or Out of Type; it rarely changes;
- the **mill spec**: PASS/FAIL per defect; it can change any time, and it counts differently
  (e.g. broken **without** quirera, while the law counts broken + quirera).

## Decision
Both live as versioned **data** (config), not as if-statements. The pipeline only produces
percentages, each tagged with its source (`measured` or `manual`). Grading functions take a table
and the percentages and return a result.

## Consequences
- Changing the mill spec is a data change, not a code change.
- Each table has its own tests (every Annex V limit, every mill limit).
- The pipeline can be replaced (v2 model) without touching the rules, and the reverse.
