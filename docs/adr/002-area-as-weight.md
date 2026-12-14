# ADR 002 - Use area as a proxy for weight

- Status: Accepted (to be checked on a scale)
- Date: 2026-12-04

## Context
IN 6/2009 expresses every limit as **% by weight**. A scan gives pixels, not grams.

## Decision
Estimate `defect weight % ≈ defect area / total area`, assuming near-constant grain thickness.

## Consequences
- No scale needed per grain; one scan gives every percentage.
- Error sources: broken pieces and quirera may be thinner than whole grains; damaged (popped)
  grains may have a different density.
- Check: in a later step, separate real portions (broken, quirera, defects), weigh them, and
  compare with the area estimate. If the error is large, add a correction factor per category,
  stored as data. The remaining error becomes a near-limit warning (ADR 006).
