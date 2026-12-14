# 06 - Synthetic eval and a vision-LLM baseline

## Context, problem and goal

Step 05 gives a Type, but we don't know how often it is wrong, or wrong in the dangerous
direction. Its margins are guesses, and spec 05 found that rajado and picado/manchado can be
under-measured by more than their margin. Goal: an eval script that measures this on the
synthetic sets, margins set from its numbers, and a baseline showing with numbers what a vision
LLM does on the same photos (for ADR 001).

## Functional requirements

1. `eval/evaluate.py DIR [--no-margin]` runs `report(classify(img))` on every PNG in DIR,
   compares it with its JSON ground truth, and prints:
   - **right Type**, **dangerous reports** (Type better than the truth), **refused** (`rescan`);
   - per column: mean error and p95 error, and the **p95 under-measurement** (truth − measured);
   - time per photo.
   It exits with code **1 if any accepted photo gives a dangerous report**, otherwise 0.
2. `norm.py` gets `is_better(type_a, type_b)` (1 < 2 < … < 5 < Out of Type), and `grade()`
   gets an optional margin, so `--no-margin` can show what the margin prevents.
3. `MARGIN_PP` is set from the eval's p95 under-measurement on a **calibration set**, then
   checked on a **separate test set** (different seeds).
4. `eval/baseline.py PNG...` sends each photo to a vision LLM through OpenRouter, asks for the
   four measured columns as JSON, grades them with **the same table**, and prints the LLM's
   Type, the true Type and the cost per photo. Run it on 5 photos.
5. Results go into the README (each set, with and without margin, time per photo) and ADR 001
   (our pipeline vs the LLM, side by side, with cost per photo).

## Non-functional requirements

- Only **synthetic** photos go to OpenRouter. The key lives in the environment
  (`OPENROUTER_API_KEY`), and `.env.example` lists it without a value.
- The eval is deterministic (same sets, same numbers), so it can run in CI later.

## Business rules

- **True Type** = the ground-truth % graded **without** a margin. Synthetic rice has no manual
  defects, so its manual columns are 0 by construction (here that is a fact, not an
  assumption).
- **Dangerous** = predicted Type better than the true Type, on a photo that was **not**
  refused. A refused photo gives no report, so it can't be dangerous. Refused photos are
  counted on their own.
- Always report the three numbers together: right Type, dangerous and refused. (A system that
  always says Out of Type is never dangerous, and useless.)
- Margin per column = p95 under-measurement on the calibration set, rounded **up** to 0.05 pp.
- Differences from the tech lead: our folders (`eval/synthetic/spread`, `.../touching`, PNG not
  JPG), English names (`avaliar` → `evaluate`, `linha_de_base` → `baseline`), a prompt for
  parboiled rice (rajado instead of gessado), and a calibration/test split. Calibrating and
  testing on the same photos would make the margins look better than they are.

## Acceptance criteria

- [ ] `is_better` tests: 2 vs 3 → better; Out of Type vs 5 → worse; 1 vs Out of Type → better
- [ ] `evaluate.py` on the spread **test** set exits 0 (no dangerous report)
- [ ] `--no-margin` numbers recorded, to show what the margin does
- [ ] touching set: refused count recorded; no dangerous report among accepted photos
- [ ] margins in `norm.py` come from the calibration set (the numbers are in the README)
- [ ] baseline run on 5 photos: Type vs truth and cost per photo recorded
- [ ] README and ADR 001 updated with the numbers; ruff clean, all tests pass

Out of scope: running the eval in GitHub Actions, real scans in the eval, the mill spec.
