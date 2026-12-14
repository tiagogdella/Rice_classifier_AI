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

## Evidence (step 06, 2026-12-14)
The same 5 synthetic scans (test set, seeds 1000-1004, 260 grains each), graded by the same
Annex V table and compared with the same ground truth:

| | Our pipeline (OpenCV) | Vision LLM (`openai/gpt-5.4-mini` via OpenRouter) |
|---|---|---|
| Right Type | **5 / 5** | **0 / 5** |
| Dangerous (better than the rice) | 0 | 0 |
| Grain count | exact (± clumps) | 227–273 (truth 260) |
| Broken + quirera error | mean 0.24 pp | up to +11.0 pp (19.8% vs 8.8%) |
| Quirera error | 0.00 pp | up to +3.9 pp (4.1% vs 0.18%) |
| Time per scan | 0.54 s, local | 3.0–4.8 s, network |
| Cost per scan | ~US$ 0 (CPU) | US$ 0.0026 |

The LLM was wrong on every scan, always toward a **worse** Type (Out of Type for Types 3–5;
Type 5 for a Type 2 sample). It did not count or measure the grains; it estimated. On this
run it erred in the safe direction, but the error is so large that the report is useless.
The tech lead's own validation (another model, white rice) saw the opposite: Types **better**
than the truth. That is the real problem: the error is big **and** its direction is not stable.

The conclusion is narrow: a general vision LLM can't **count and measure** hundreds of grains
in one photo. Version 2 tests something different: a model trained on single grains labeled by
the grader.

## Consequences
- Deterministic and auditable: every grain has measurements that explain the report.
- Fast (1-2 s per scan), no GPU, no per-call cost, works offline.
- Thresholds come straight from the norm (e.g. broken < 4.50 mm), so each rule has a test.
- Color rules need tuning; v2 replaces them with a model trained on grains labeled by the grader.
