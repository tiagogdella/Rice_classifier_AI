# 05 - Measure each grain and apply IN 6/2009

## Context, problem and goal

Step 04 finds the grains, but nothing measures them yet. Goal: measure each grain, label it,
and turn all the grains of one sample (several scans) into **% by weight** and the **Type**
(Annex V, parboiled). The tech lead's script was written for white rice (gessado, another
table), so it is adapted here.

## Functional requirements

1. `measure(img, labels, px_per_mm)` → one `Grain` per label: length and width in mm (minimum
   rotated rectangle), area in px, brightness, stain share, black-point share, red share.
   Color is read from the **core** (the grain minus its darker border).
2. Each grain gets a **size label** (whole, broken, quirera) and a separate **defect label**
   (none, rajado, picado/manchado).
3. A blob wider than **1.45 × the sample's median width** is a **clump** (grains side by side).
4. `report(grains, manual)` combines the grains of **all scans** of one sample, adds the
   grader's manual columns, and returns the % by weight, the Type, `border` and `rescan`.
5. `norm.py` holds Annex V as data (`TYPE_LIMITS`, Out-of-Type notes, `MARGIN_PP`) and `grade()`.
   It has no OpenCV.
6. A debug picture colors each grain by its defect.

## Non-functional requirements

- `norm.py` knows only percentages, so the v2 model can reuse it unchanged.
- Color thresholds are **relative to the sample's median grain**, so the scanner light does not
  change the rule.

## Business rules

- **Size:** width < 1.60 mm → quirera; length < 4.50 mm (3/4 of 6.00) → broken; otherwise
  whole. Exactly 4.50 → whole.
- **Size and defect are independent:** a picado broken grain counts in **both** columns. The
  tech lead's single chain would count it as picado only, so the broken % comes out too low,
  which is a dangerous report.
- **One defect per grain**, the most severe wins: rajado > picado/manchado.
- Starting thresholds (to check on synthetic grains): stain = core darker than 80% of the
  grain's brightness on > 2% of the core; black point = darker than 35% on > 0.3%; rajado =
  core redder than the sample's median.
- **Weight = area** (ADR 002). **Clumps are left out** of the percentages. Counting them as
  whole could hide broken grains. If clumps are > 5% of the area, `rescan` = true.
- **Type** = the best Type whose every column is ≤ its limit (the norm says "max"). Above
  Type 5 → Out of Type. Non-parboiled > 0.30% or marinheiro > 5 per 1000 g → Out of Type.
- **Missing manual column → INCOMPLETE**, never 0%.
- **Margin per measured column** (provisional until the step 06 eval): broken + quirera 0.5,
  quirera 0.1, rajado 0.25, picado/manchado 0.25 pp. Manual columns get no margin. A flat
  0.5 pp would make Type 1 impossible (quirera limit 0.40).
- **Border** = the Type with the margin is worse than without it → the grader checks by hand.

## Acceptance criteria

- [x] broken 4.0 + quirera 0.1, the rest within Type 1 → Type 1
- [x] broken + quirera 4.6 → Type 2
- [x] rajado 4.5 → Out of Type
- [x] rajado 0.9 (+0.25 margin = 1.15 > 1.00) → Type 2, border = true
- [x] a missing manual column → INCOMPLETE
- [x] non-parboiled 0.31 → Out of Type
- [x] quirera 0.0 with margins → Type 1 is still reachable
- [x] a drawn 6.0 × 1.8 mm grain at several angles → length and width within 0.1 mm
- [x] a picado broken grain → broken **and** picado/manchado
- [x] synthetic samples: measured % close to the step 03 ground truth (tolerance set here,
      tightened in step 06)
- [ ] 20 grains in the debug picture checked by eye
- [x] ruff clean, all tests pass (81)

## Results (2026-12-10)

- The size rule moved to `norm.py`, so the generator and the classifier share one copy.
- Length error on synthetic grains: median −0.003 mm (worst 5%: −0.10 mm). Size label right
  for 258 of 259 grains.
- Defect thresholds kept from the tech lead, except black point > 0.2% (they used 0.3%). Rajado
  red is measured against the **sample's** median: against the grain's own median, 74 of 220
  rajados were missed. On spread photos, 220/220 rajados are caught, and 12 of 7,391 good grains
  are wrongly called picado/manchado.
- Measured % vs ground truth, 30 spread scans (pp, worst case): broken + quirera −0.00 / +2.07,
  quirera −0.11 / +0.38, rajado −0.46 / +0.17, picado/manchado −0.45 / +0.81.
  **For step 06:** broken + quirera never comes out under the truth (safe), but rajado,
  picado/manchado and quirera can come out under by more than their margins. The eval must set
  the real margins.
- First real scan (300 dpi, dark cloth): the background works, but grains were too crowded and
  the outline sits slightly inside the translucent edge. Next real scan: 600 dpi, 300–400
  grains spread apart; compare lengths with a caliper.

Out of scope: the mill spec, pin-prick vs picado, the eval and the real margins (step 06), API, DB.
