# 06 - Synthetic eval and a vision-LLM baseline

## Context, problem and goal

Step 05 gives a Type, but we don't know how often it is wrong, or wrong in the dangerous
direction. The first eval run showed that the safety margin cost accuracy (29 → 24 right on a
held-out set) and bought no safety, so the report becomes **honest**: the Type as measured, plus
a near-limit warning (ADR 006, which replaces ADR 003). Goal: an eval that measures right Type,
dangerous reports (warned and silent) and the uncertainty per column, and a baseline showing
with numbers what a vision LLM does on the same photos (for ADR 001).

## Functional requirements

1. `eval/evaluate.py DIR` runs `report(classify(img))` on every PNG in DIR, compares it with its
   JSON ground truth, and prints: **right Type**, **dangerous** (split into **warned** and
   **silent**), **warned photos**, **refused** (`rescan`); per column: mean error, p95 error,
   and **p95 under-measurement** (truth − measured); time per photo. It exits with code **1 if
   any accepted photo gives a silent dangerous report**.
2. `norm.py`: `is_better(a, b)`. `MARGIN_PP` becomes `UNCERTAINTY_PP`. `grade()` returns the
   Type **without** any margin, plus `near_limit`: the measured columns where measured +
   uncertainty crosses the reported Type's limit. (`border` is replaced by `near_limit`.)
3. `UNCERTAINTY_PP` is set from the p95 under-measurement on a **calibration set** of 200 spread
   photos, then checked on a **separate test set** (other seeds).
4. `generate.py` gets an option to make a **near-limit set**: low broken, with rajado and
   picado/manchado drawn close to their Type 1–2 limits. That's where warnings matter.
5. `eval/baseline.py PNG...` sends each photo to a vision LLM through OpenRouter, asks for the
   four measured columns as JSON, grades them with **the same table**, and prints the LLM's
   Type, the true Type and the cost per photo. Run it on 5 photos.
6. Results go into the README (each set, time per photo) and ADR 001 (our pipeline vs the LLM,
   side by side, with cost per photo).

## Non-functional requirements

- Only **synthetic** photos go to OpenRouter. The key lives in the environment
  (`OPENROUTER_API_KEY`), and `.env.example` lists it without a value.
- The eval is deterministic (same sets, same numbers), so it can run in CI later.

## Business rules

- **True Type** = the ground-truth % graded as is. Synthetic rice has no manual defects, so its
  manual columns are 0 by construction (here that is a fact, not an assumption).
- **Dangerous** = reported Type better than the true Type, on a photo that was **not** refused.
  **Silent** = dangerous with no near-limit warning. Only silent ones fail the build (ADR 006).
- Always report right Type, dangerous, warned and refused together. (Warning on every photo is
  never silent, and useless.)
- Uncertainty per column = p95 under-measurement on the calibration set, rounded **up** to
  0.05 pp.
- Differences from the tech lead: no margin on the Type (ADR 006), our folders
  (`eval/synthetic/...`, PNG not JPG), English names (`avaliar` → `evaluate`, `linha_de_base` →
  `baseline`), a prompt for parboiled rice (rajado instead of gessado), and a calibration/test
  split.

## Acceptance criteria

- [x] `is_better` tests: 2 vs 3 → better; Out of Type vs 5 → worse; 1 vs Out of Type → better
- [x] `grade` tests: rajado 0.9 → Type 1 with a rajado warning; rajado 0.5 → Type 1, no warning
- [x] `UNCERTAINTY_PP` comes from the 200-photo calibration set (the numbers are in the README)
- [x] test set and near-limit set: **0 silent dangerous**; right/warned/refused recorded
- [x] touching set: refused count recorded; no silent dangerous among accepted photos
- [x] baseline run on 5 photos: Type vs truth and cost per photo recorded
- [x] README and ADR 001 updated with the numbers; ruff clean, all tests pass (102)

Results: see README "Eval results" and ADR 001 "Evidence". Also found: a bad find-and-replace
had overwritten two Type tests that still passed; fixed in its own commit.

Out of scope: running the eval in GitHub Actions, real scans in the eval, the mill spec.
