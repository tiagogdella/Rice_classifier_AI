# ADR 001 - Measure grain by grain with classic computer vision

- Status: Accepted
- Date: 2026-12-04

## Context
The norm defines defects per grain (length in mm, sieve size, color spots) and grades by
weight %. A 100 g sample has ~5,000 grains. Options: measure each grain with OpenCV, or send
the photo to a vision LLM and ask for the Type.

## Decision
Segment each grain with OpenCV and measure it (length, width, area, color). Grading is plain
code over those numbers. A vision LLM is used only as a **baseline** in the eval, to show the
difference with numbers.

## Consequences
- Deterministic and auditable: every grain has measurements that explain the report.
- Fast (1-2 s per scan), no GPU, no per-call cost, works offline.
- Thresholds come straight from the norm (e.g. broken < 4.50 mm), so each rule has a test.
- Color rules need tuning; v2 replaces them with a model trained on grains labeled by the grader.
