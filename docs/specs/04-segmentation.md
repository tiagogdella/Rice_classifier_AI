# 04 - Segmentation: Otsu, hole fill, watershed

## Goal

Write `segment(img, px_per_mm)` in `api/classify.py`. It returns a label image with
**0 = background and 1..N = one label per grain**. On the spread synthetic photos
(touch probability 0.01), the grain count must be within **±5** of the ground truth,
and a test checks it. A debug picture with each grain's contour must be easy to make,
so we can look at the result.

## Context

- Step 03 gave us synthetic scans with a ground truth (`generate.py`, `eval/synthetic/`).
- Every later step (size, color, weight) works **per grain**, so first we must find the grains.
- The tech lead's step gives a reference version (in Portuguese, `segmentar`). We ran it on our
  50 synthetic photos first. It works, but three problems showed up (see Decisions).

## Design

```
 image (BGR)
   |  gray + blur + Otsu threshold        -> grain / background (black and white)
   |  morphological open                  -> remove specks
   |  fill holes (outer contours, filled) -> picado points and stains become grain again
   v
 mask ----> distance transform: each pixel = distance to the background
   |          (high in the middle of a grain, low at the edges and at the "necks")
   |
   |  seeds: points above 70% of the highest distance within 1 mm,
   |         small seeds (rounding noise) dropped, one seed per grain
   v
 watershed on the DISTANCE relief, starting from the seeds
   |  give back the 1-px border lines to the grain next to them
   v
 labels: 0 = background, 1..N = grains          N = labels.max()
```

Watershed analogy: the distance map is a landscape turned upside down. The middle of each
grain is a valley floor. Water rises from each seed, and where two lakes meet (a neck between
two grains) a wall is built. Each lake is one grain.

Files:

| File | What |
|---|---|
| `api/classify.py` | `foreground_mask`, `find_seeds`, `segment`, `draw_debug`, and a small CLI |
| `api/tests/test_segment.py` | segmentation tests (name contains `count`, for `pytest -k count`) |

CLI, to look at a result (the output goes to an ignored folder):

```bash
uv run python classify.py eval/synthetic/spread/sample-001.png eval/synthetic/debug-001.png
```

## Decisions

Numbers measured on the 30 spread + 20 touching photos from step 03.

| # | Decision | Alternative (the tech lead's version) | Why |
|---|---|---|---|
| 1 | Drop seeds smaller than **0.025 mm²** (10 px) | Keep every seed | At the tip of a long grain, a single pixel passed the 70% threshold through rounding and became a second "grain". Spread error went from **+5 to at most −2**. |
| 2 | Seed threshold = 70% of the max **within 1.0 mm** (`cv2.dilate` on the distance map) | 70% of the max **of the whole connected blob** | Blur + Otsu can join a quirera to a close neighbor with a thin bridge. The blob's max then comes from the big grain, and the quirera gets no seed and **disappears**. That is the same failure the tech lead warns about for a single threshold over the whole photo, one level down. With the local window: **0 lost quirera** (8 lost before). |
| 3 | Watershed floods the **distance relief**, not the photo | Flood the color photo | On the photo, the grain's noise and shading let the background eat the grain's edges: the worst 5% of grains lost **42%** of their area. On the distance relief, median area error is **0.2%**. Step 05 turns area into weight, so this matters. |
| 4 | Give the 1-px watershed lines back to the next grain | Leave them as background | Those lines run around every grain and cost about 7% of its area. |
| 5 | Vectorized seeds (one pass for the whole image) | Python loop over each blob | 3.4 s → **0.4 s** per photo, same result. |
| 6 | Keep `cv2.watershed` | `scipy.ndimage.watershed_ift` | Tried: not better (more grains with area error over 10%) and slower. |
| 7 | `segment` takes `px_per_mm` | Window sizes in pixels | Sizes are in mm, so they stay right when the scanner's dpi changes (synthetic 20 px/mm, a 600 dpi scan is 23.6 px/mm). |
| 8 | Returns only `labels` (0 = background, 1..N grains) | Return the raw watershed markers (−1 lines, 1 = background, 2.. grains) and the mask | A simple contract for step 05: `labels.max()` is the count, `labels == i` is grain *i*. |

Names follow spec 02: `segmentar` → `segment`, `classificar.py` → `classify.py`,
test filter `-k contagem` → `-k count`.

## Known limits (left for later steps)

- **Two grains side by side** (parallel, no neck) stay one blob. The touching set still
  undercounts by up to 7. The tech lead's plan: step 05 flags these blobs by width, and the
  API refuses a photo where they are over 5% of the area (step 07).
- A quirera very close to a grain can still **take part of that grain's area** across the
  bridge (about 0.5% of grains on spread photos are off by more than 10%). The count stays
  right. Step 05 should check area per grain against the ground truth and decide if this matters.
- Real scans can differ from synthetic ones (dust, shadows, background texture). We check that
  when the scanner arrives (ADR 005).

## Out of scope

- Measuring length, width and size labels (step 05).
- Color and defects.
- Splitting side-by-side grains.

## Tasks

1. [x] Branch `step/04-segmentation`.
2. [x] `classify.py`: `foreground_mask` + `find_seeds` + `segment`.
3. [x] `tests/test_segment.py`: synthetic shape tests + the count test against the ground truth.
4. [x] `draw_debug` + CLI; open a debug picture and look at it.
5. [x] `ruff check`, `ruff format`, all tests pass (39); commit. Merge into `main`: open.

## Results (2026-12-09)

- All 39 tests pass (16 generator + 2 smoke + 21 segmentation). `-k count` runs the ground-truth count.
- `debug-028.png`: 259 grains found, 260 in the truth. Checked by eye: the quirera next to a
  grain has its own contour, and the miss is a side-by-side pair.
- **Side-by-side pairs, explained.** In the photo, a 1-px black line separates the two grains.
  The 5x5 blur before Otsu erases it, so the mask is one fat blob with no neck. The watershed
  then keeps one label (a merge) or cuts across the wrong way. Both errors push the Type
  **down** (two short pieces look broken; a merged blob is too wide and step 05 flags it), so
  they are not dangerous reports. How we handle it: the ±5 tolerance here, the width flag in
  step 05, the API refusing the photo in step 07, and spreading the grains in the lab.
- **Option to test with a real scan:** less blur would keep the thin black line and split
  these pairs, but it lets in more noise. Decide with a real 600 dpi scan, not with synthetic
  images.

## How we test it

Small drawn images (fast, exact answer):
- empty image → 0 grains
- one long grain at 12 angles → always 1
- black point (picado) inside a grain → still 1
- quirera 6 px from a whole grain → 2 (**fails** on the tech lead's version)
- two grains touching tip to tip → 2

Against the step 03 ground truth (one full spread sample, seed 4):
- **count within ±5** (the tech lead's "done" rule)
- count never above the truth: more labels than grains means a grain was cut in two (**fails** on the tech lead's version)
- 95% of grains keep their area within 5% (**fails** on the tech lead's version: 45%)

Plus: `draw_debug` returns a picture the same size, with green contours.

Command: `uv run pytest -k count -q` (just the count test), `uv run pytest -q` (everything).

## Concepts to learn

- **Otsu threshold:** picks the gray level that best splits the histogram into two groups, with no
  hand-tuned number.
- **Morphology** (open, dilate): small shape operations on a mask, like an eraser or a marker pen.
- **Distance transform:** turns a shape into a "height map": far from the edge = high.
- **Watershed with markers:** split touching objects by flooding from seeds.
- **Local vs global thresholds:** one number for everything fails when objects differ in size.
  Compare with the neighborhood.
- **Test against the reference, not just the rule:** a test that also fails on the old version
  proves it catches the bug.
- **Look at the output:** the count was right while the areas were wrong; only the debug
  picture showed it.
