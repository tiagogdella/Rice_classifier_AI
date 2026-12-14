# Rice Classifier AI

Turns the ~20-minute manual grading of **parboiled polished rice** into a scan and a report,
following the Brazilian grading standard **IN MAPA nº 6/2009** (Annex V).

> Status: step 01 (requirements). No code yet. See [docs/specs/](docs/specs/).

## What it does (v1)

A 100 g sample is spread on a matte background and scanned on a flatbed scanner (600 dpi, PNG).
For each grain, the system:

1. **Segments** it (OpenCV).
2. Labels its **size**: whole, broken or quirera.
3. Labels its **defect**: none, red-streaked (rajado) or pecked/stained (picado/manchado).
4. Converts **area to weight %** (the norm uses weight).
5. Combines the measured % with the % **entered by the grader** and returns:
   - the legal **Type** (1 to 5, or Out of Type) from Annex V, and
   - a **mill spec** PASS/FAIL per defect.

## What it does NOT do (v1)

- It does **not** replace the grader. The grader reviews and signs every report.
- It does **not** measure: non-gelatinized (the norm needs polarized light), moldy, fermented and
  blackened, damaged, foreign matter, non-parboiled grains, hulled grains (marinheiro).
  The grader enters those.
- If any column is missing, the report says **INCOMPLETE**. It never assumes 0%.

**Safety rule:** the Type is reported as measured, with a **near-limit warning** when the
measurement error could cross a Type limit; the grader confirms those (ADR 006).

## Defects measured by the system

| Defect | Rule (IN 6/2009) | Signal in the image |
|---|---|---|
| Broken (quebrado) | length < 3/4 of class minimum; longo fino -> **< 4.50 mm** | Length |
| Quirera | passes the 1.60 mm round-hole sieve | Width < 1.60 mm |
| Red-streaked (rajado) | red or black point or streak | Red line along the grain's length |
| Pecked / stained (picado / manchado) | dark spot, insect damage; parboiled: dark yellow/brown at germ | Small black point; brown at the base |

Class: **longo fino** (minimum whole grain length 6.00 mm).

## Legal Type table - IN 6/2009, Annex V (parboiled polished, max % by weight)

| Type | Foreign matter & impurities | Moldy, fermented & blackened | Non-gelatinized | Damaged | Red-streaked | Pecked or stained | Total broken + quirera | Quirera (max) |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.05 | 0.20 | 20.00 | 0.50 | 1.00 | 1.75 | 4.50 | 0.40 |
| 2 | 0.10 | 0.40 | 25.00 | 1.00 | 1.50 | 3.00 | 7.00 | 0.50 |
| 3 | 0.15 | 0.60 | 35.00 | 1.50 | 2.00 | 4.50 | 9.00 | 0.75 |
| 4 | 0.20 | 0.80 | 45.00 | 2.00 | 3.00 | 6.00 | 11.00 | 1.00 |
| 5 | 0.25 | 1.00 | 55.00 | 3.00 | 4.00 | 8.00 | 15.00 | 1.25 |

Above Type 5 -> Out of Type. Also Out of Type: non-parboiled grains > 0.30%, or hulled grains
(marinheiro) > 5 per 1000 g.

## Mill internal spec (% by weight, max)

| Defect | Max % | Source |
|---|---|---|
| Broken (excluding quirera) | 4.5 | Measured |
| Pecked + stained | 1.75 | Measured |
| Red-streaked | 1.0 | Measured |
| Fermented (ardidos) | 0.2 | Manual |
| Damaged | 0.5 | Manual |

## Photo protocol (draft)

1. Quarter down to ~100 g. Weigh it and write it down.
2. Spread the grains **without touching** on a **smooth matte black** background
   (proposed, see [ADR 005](docs/adr/005-scan-background.md)).
3. Put a **10 mm white square** in a corner (scale check).
4. Flatbed scanner, **600 dpi**, color, **PNG or TIFF, never JPEG**.
5. ~5,000 grains per 100 g -> **5-6 scans per sample**, one report.

## Baseline

| | Manual grading today | Target |
|---|---|---|
| Time per sample | ~20 min | scan + report, grader reviews |

## Decisions

Architecture decision records in [docs/adr/](docs/adr/):

- [001 - Measure grain by grain](docs/adr/001-measure-grain-by-grain.md)
- [002 - Area as weight](docs/adr/002-area-as-weight.md)
- [003 - When in doubt, drop one Type](docs/adr/003-when-in-doubt-drop-one-type.md) (superseded by 006)
- [004 - Law and mill policy as data](docs/adr/004-law-and-mill-policy-as-data.md)
- [005 - Scan background](docs/adr/005-scan-background.md) (Proposed)
- [006 - Report as measured, warn near limits](docs/adr/006-report-as-measured-warn-near-limits.md)

## Legal sources

- IN MAPA nº 6, de 16/02/2009 (D.O.U. 18/02/2009, Seção 1), Annex I and Annex V.
- IN MAPA nº 2, de 06/02/2012 (amends IN 6/2009; Annex V unchanged).
