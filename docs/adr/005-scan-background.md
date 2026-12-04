# ADR 005 - Scan background color

- Status: **Proposed** (confirm with one 600 dpi PNG scan)
- Date: 2026-12-04

## Context
Parboiled grains are amber and translucent. The background must make every grain easy to
separate (segmentation) and keep defects visible (color). Candidates: matte black, blue, white.

First test (phone photos, ~300 grains, black fabric vs white paper):
- **Black:** very high contrast; brown/orange stains clearly visible. Fabric texture and glitter
  add noise.
- **White:** low contrast at grain edges; the white shows through the translucent grains and
  changes their color; paper lines and faint shadows.

## Decision (proposed)
**Smooth matte black** (cardstock or EVA foam, no texture, no gloss).
The known risk of black, hiding blackened grains, is low in v1 because blackened grains are
entered manually by the grader.

## To accept this ADR
Scan ~30 spread grains (good, broken, quirera, rajado, picado, manchado) at 600 dpi PNG on
smooth matte black, and on blue as a backup. Accept if every grain outline and every defect is
clearly visible.

## Consequences
- If blackened grains are measured later (v2), this decision must be reviewed.
