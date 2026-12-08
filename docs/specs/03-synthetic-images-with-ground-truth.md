# 03 - Synthetic images with ground truth

## Goal
Write `api/generate.py`, which draws fake scans of parboiled polished rice where we already
know the answer: every grain's size label, defect label and area, plus the sample's weight
percentages. Same seed -> byte-identical images and JSON.

## Context
- Before the first real grain is scanned (scanner still on its way), the classifier needs
  images with a known answer (gabarito) to be built and tested against.
- The guide's generator is for **white polished rice** (gray grains, chalky/gessado, stained in the
  middle). Our rice is **parboiled** (spec 01), so colors and defects change.
- Depends on: spec 01 (rules, defects, ADR 005 black background), spec 02 (project).
- A synthetic eval proves the **code does what we intend**. Only the real eval (later step)
  proves it works at the mill.

## Design

### Command
```
cd api
uv run python generate.py eval/synthetic/spread   30 0.01
uv run python generate.py eval/synthetic/touching 20 0.08
                          └ output folder         │  └ touch_prob: chance a grain touches the previous one
                                                  └ number of samples
```
Optional `--seed` (default 0). Sample `k` uses seed `seed + k`, so sample 7 is the same whether
we generate 10 or 30 samples.

### Data flow
```
 seed ──> rng (one numpy Generator, passed to every function; no global random state)
            │
            ├─ sample_rates(rng)          per-sample defect rates (so samples span Types 1-5)
            ├─ make_grain(rng, rates)     -> GrainSpec: size label, defect, length_mm, width_mm
            ├─ place(...)                 -> center + angle, no overlap (or touching, by touch_prob)
            ├─ draw_grain(img, ...)       -> paints body + defect, returns area_px
            └─ build_truth(...)           -> per-grain list + percent_by_weight
                                     │
                     sample-000.png  +  sample-000.json
```
Pure functions; only `main()` touches the disk.

### What a grain looks like (parboiled, on black)
| Kind | Drawing |
|---|---|
| Body (all grains) | **amber, translucent** ellipse, lighter in the middle and darker at the edge; the shading **rotates with the grain** (u along the length, v across) |
| Rajado | **subtle** red streak along the long axis, blended into the grain (alpha 0.25-0.5 per grain, soft edges), plus a faint red tint (grader, 2026-12-04; "a very subtle red", 2026-12-08). Calibrate `RAJADO_STRENGTH` on real scans |
| Picado | **1 small black point** (diameter ~0.2-0.3 mm), sometimes 2 (grader: weevil bite) |
| Manchado | **dark yellow-brown area at one end** of the grain (norm: "na base ou região do germe") |
| ~~Gessado~~ | **removed**: chalky is not a parboiled defect (Annex V has no column for it) |

### Size labels and ranges (longo fino)
Rule from spec 01: whole if `length_mm >= 0.75 * 6.00 = 4.50`; quirera if it passes the 1.60 mm
sieve, modeled as `width_mm < 1.60`.

| Size label | length_mm | width_mm | Notes |
|---|---|---|---|
| whole | 6.0-7.4 | 1.7-2.1 | typical longo fino (**provisional**, check on real scans) |
| broken | 2.0-4.49 | 1.6-2.1 | retained on the sieve |
| quirera | 1.6-2.5 | 0.9-1.5 | passes the sieve (width 1.55 would round to 1.60 at 20 px/mm) |
| **edge band** | 4.2-4.8 | 1.7-2.1 | ~10% of whole/broken grains, to test the 4.50 mm boundary |

The label is computed from the size **actually drawn** (after rounding to pixels), not from the
random number before rounding, so the truth matches the image exactly.

**Defects only on whole and broken grains.** Quirera gets `defect = "none"`: the norm sieves
quirera out first and weighs it (art. 36 § 2), then looks for defects in whole and broken.

### Per-sample rates (so the eval covers every Type)
Each sample draws its own rates, by grain count:
broken 2-16%, quirera 0-3%, rajado 0-4%, picado/manchado 0-8%.
Area-based percentages in the JSON are what count; these rates only spread the samples.

### Ground truth JSON (`sample-000.json`)
```json
{
  "schema_version": 1,
  "image": "sample-000.png",
  "seed": 0,
  "px_per_mm": 20.0,
  "class_min_mm": 6.0,
  "touch_prob": 0.01,
  "grains": [
    {"id": 0, "cx": 412.0, "cy": 980.5, "angle_deg": 37.0, "length_mm": 6.85, "width_mm": 1.9,
     "area_px": 4091, "size": "whole", "defect": "none", "touches_previous": false}
  ],
  "percent_by_weight": {
    "broken": 6.12, "quirera": 0.41, "broken_plus_quirera": 6.53,
    "rajado": 1.20, "picado_manchado": 2.95
  }
}
```
- `percent = area of that group / total area of all grains * 100` (ADR 002), 2 decimals
  (the norm asks for 2 decimals, art. 36 § 6 IV).
- `broken` alone is also what the mill spec uses (broken **excluding** quirera).
- Only the 5 measured columns. Manual columns (spec 01) are not part of synthetic samples, and
  the Type is computed by the grading step later, not stored here.

### Image
- PNG (lossless; spec 01 says never JPEG), 3 channels BGR, black background.
- `PX_PER_MM = 20` (lighter files; real scans are 600 dpi = 23.6 px/mm).
  Because of that, **scale is an input**: it is written in the JSON, and the classifier will
  receive `px_per_mm` as a parameter, never as a hard-coded constant.
- ~260 grains per image, as in the guide.

## Decisions
| Decision | Alternatives | Why |
|---|---|---|
| Parboiled colors and defects (rajado, picado, manchado) | Copy the guide (gray, gessado) | Our rice and our norm table; gessado has no column in Annex V |
| PNG | JPEG (guide) | JPEG changes colors and edges, which we measure (spec 01) |
| One `np.random.Generator` passed as a parameter | `random.Random` + global `np.random.seed` (guide) | One source of randomness, no hidden global state; easy to test |
| Seed per sample = `seed + k` | One seed for the whole run | Sample k does not change when the count changes |
| Outputs in `eval/synthetic/`, **not committed** (gitignored) | Commit the images | They are derived files: code + seed rebuild them. Commit sources, not outputs |
| `eval/synthetic/spread` and `eval/synthetic/touching` | `eval/fotos`, `eval/encostadas` | English names; keep `eval/photos/` for real scans |
| Truth from the drawn (rounded) size | From the random size | The answer key must match the pixels exactly |
| Edge band around 4.50 mm | Only clear-cut sizes | The boundary is where errors change the Type |
| `px_per_mm` in the JSON | Hard-coded constant | Real scans have a different scale; the classifier must read it |
| `argparse` CLI | `sys.argv` | Clear `--help` and errors, still standard library |

## Out of scope
- Any classifier code (segmentation, measurement), grading by Type, eval script.
- Manual columns (non-gelatinized, ardidos, damaged...), pin-prick marks ("alfinetadas",
  not a defect), blackened grains.
- Realistic textures; the synthetic images only need to be **good enough to build the code**.

## Tasks
1. [x] Branch `step/03-synthetic-images`
2. [x] `.gitignore`: add `api/eval/synthetic/`
3. [x] `generate.py` part 1: constants, `GrainSpec`, `sample_rates`, `make_grain`
4. [x] Tests for part 1 (size labels follow the rule; quirera has no defect)
5. [x] `generate.py` part 2: `draw_grain` (body + rajado + picado + manchado)
6. [x] `generate.py` part 3: placement (no overlap; touching by `touch_prob`)
7. [x] `generate.py` part 4: `build_truth`, `build_sample`, `main()` with argparse, PNG + JSON
8. [x] Tests for parts 2-4 (16 tests pass in total)
9. [x] Generate both sets (30 spread, 20 touching); reproducible (`diff -r`: identical)
10. [ ] Show 1-2 images to the grader: "would you call this rajado / picado / manchado?"
11. [ ] Merge, push

## Findings (2026-12-08) - for the eval step
- **Type coverage by broken + quirera:** most samples are Type 2-4; Type 1 is rare (2 of 50) and
  none is Out of Type by broken (max 11.65%). The mill targets Type 1, so the eval set needs
  more samples there: tune `sample_rates` (e.g. a share of samples with broken 1-4%).
- **Nice edge case:** spread sample-018 has broken + quirera = **4.50%**, exactly the Type 1 limit.
- **Granularity:** with ~260 grains, one grain ≈ 0.4% of the area; the rajado Type 1 limit
  (1.00%) is ~2.5 grains. A real 100 g sample has ~5,000 grains over 5-6 scans, so **one report
  must combine several scans**; grading one image alone is too coarse.

## How we test it
Automated (`tests/test_generate.py`, small images for speed):
- Same seed -> identical JSON and identical pixels; different seed -> different.
- Every `size` label follows the rule: `length_mm >= 4.50` <-> whole; quirera <-> `width_mm < 1.60`.
- Quirera grains have `defect == "none"`.
- `percent_by_weight` equals the area sums recomputed from `grains`.
- With `touch_prob = 0`, the number of separate blobs in the image (OpenCV connected components)
  equals the number of grains: nothing touches.
- Every grain lies fully inside the image.

Manual (from the guide):
- Run the generator twice into two folders; `diff -r` prints nothing.
- Open 3 images: every defect is visible. **If you can't see it, the system won't either.**

## Done when
`eval/synthetic/spread` (30) and `eval/synthetic/touching` (20) exist with JSON ground truth,
the generator is reproducible, and the tests pass.

## Concepts to learn
- **Ground truth before the model:** build the answer key first, then the thing it grades.
- **Reproducibility:** seeded randomness; no hidden global state; a run you can repeat exactly.
- **Derived artifacts:** commit code and seeds, not the files they produce.
- **Test the boundaries:** errors near 4.50 mm change the Type, so the data must include them.
- **Scale as input, not a constant:** the same code must work for 20 px/mm and 23.6 px/mm.
- **Synthetic vs real eval:** synthetic proves the code; only real scans prove the product.
- **Separation of concerns:** pure functions build the sample; only `main()` does I/O.

## Open questions
- [ ] Grader: typical length range of whole grains for this rice (confirm 6.0-7.4 mm).
- [ ] Grader: how big is a picado black point vs a pin-prick ("alfinetada", not a defect)?
