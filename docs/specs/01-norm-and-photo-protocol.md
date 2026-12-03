# 01 - Understand the norm and write the photo protocol (parboiled rice)

## Goal
Before any code, write down the rules the system must follow for **parboiled polished rice**.
Deliver an initial README with the defects we measure, the legal Type table, the mill's
internal spec, the photo protocol, today's manual grading time, and 4 short ADRs.

## Context
- The mill processes **parboiled rice** ("arroz parboilizado"): soaked and steamed in the husk,
  so the starch gelatinizes and the grain becomes **amber and translucent**.
- Legal basis: **IN MAPA nº 6/2009**, as amended by **IN nº 2/2012** (it added/rewrote the
  parboiled tables). No newer federal rule was found (search done 2026-12-03); confirm on SISLEGIS.
- Percentages are **by weight**, over at least **100 g** taken by quartering 1 kg.
- The tech lead's original step assumed polished (white) rice. The parboiled changes below
  must be shared with the tech lead.

## Design

### Two rule sets: law vs mill policy
```
           measured % per defect (the pipeline only measures)
                          |
          +---------------+---------------+
          v                               v
  [Legal grading]                  [Mill spec check]
  norm table -> Type 1..5          mill limits -> PASS/FAIL per defect
  or Out of Type                   (stricter than the law, can change anytime)
```
Both are **data** (config), not code. The pipeline never knows which table is used.

### Defects (parboiled, IN 6/2009) and how we could detect them
| Defect (PT) | English | Definition (summary) | Signal in the image |
|---|---|---|---|
| Quebrado | Broken | < 3/4 of class minimum length, retained on 1.60 mm sieve | Length (mm) |
| Quirera | Small fragment | Passes the 1.60 mm sieve | Width/area (mm) |
| Não gelatinizado | Non-gelatinized | Starch not gelatinized (poor parboiling); opaque | Opaque/whitish vs amber translucent |
| Ardido | Fermented | Dark yellow grain that stands out, brownish/reddish | Hue/darkness of the whole grain |
| Manchado | Stained | Dark yellow to brown at base/germ (heat burn) | Local dark area at one end |
| Picado | Pecked | Visible hole/puncture (tiny pin marks don't count) | Small dark spot |
| Enegrecido | Blackened | Black over the whole surface | Very dark grain (**risk on black background**) |
| Danificado | Damaged | Popped in parboiling or long cracks that change shape | **Shape** (outline irregularity), cracks |
| Rajado | Red-streaked | Red streaks on the grain | Reddish lines |
| Barba branca | **TBD** | **Ask the grader for the exact definition + sample photo** | TBD |

### Legal Type table (parboiled polished, % by weight) - TBD
Copy from the **official** IN 6/2009 / IN 2/2012 annex (SISLEGIS). Do NOT use secondary sources.
| Type | Ardidos/enegrecidos | Non-gelatinized | Damaged | Pecked/stained | Rajados | Broken + quirera | Quirera |
|---|---|---|---|---|---|---|---|
| 1-5 | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
(Columns are a guess; use exactly the columns the official table has.) Above Type 5 -> Out of Type.

### Mill internal spec (from the mill, % by weight, max)
| Defect | Max % |
|---|---|
| Broken (quebrado) | 4.5 |
| Fermented (ardidos) | 0.2 |
| Damaged (danificados) | 0.5 |
| Stained + pecked | 1.75 |
| Red-streaked (rajados) | 1.0 |
| Barba branca | 0.01 |
Confirm with the grader: does "broken 4.5%" include quirera or not?

### v1 scope (proposal - to confirm with tech lead)
- **Measured by the system:** broken + quirera (length), non-gelatinized (opacity),
  ardidos and stained/pecked (color).
- **Still by hand, and the report says so:** damaged, rajados, barba branca, blackened,
  moldy, foreign matter, non-parboiled grains.
- Reason: start with the strongest image signals; add the others when the eval shows we can.

### Key parameter
- `CLASS_MIN_MM`: minimum length of the class (ask the grader; e.g. long-grain fine 6.0 mm).
- Broken threshold = `0.75 * CLASS_MIN_MM`.

### Photo protocol (draft - background pending experiment)
1. Quarter down to ~100 g. **Weigh and write it down.**
2. Spread grains **without touching** on a matte background (color: see experiment below).
3. Put a **10 mm white square** in a corner (scale check: ≈ 236 px at 600 dpi).
4. Flatbed scanner, **600 dpi**, color, **lossless (PNG/TIFF), never JPEG**.
5. ~5,000 grains per 100 g -> ~800-1,000 per A4 -> **5-6 scans per sample**, one report.

**Background experiment (before choosing):** scan the same ~30 grains (good, non-gelatinized,
ardido, stained, blackened if available) on **matte black, matte blue and matte white**.
Pick the background where every class is visibly separable. Record it in ADR 005.
Concern: black hides blackened grains; white hides opaque non-gelatinized grains.

### Area as weight
`defect weight % ≈ defect area / total area` (assumes near-constant thickness).
Risk for parboiled: popped/damaged grains may have a different density. Check on a scale in step 9.

## Decisions
| Decision | Alternatives | Why |
|---|---|---|
| Flatbed scanner | Handheld phone | Fixed scale and even light (phone only in v3, on a stand) |
| Lossless PNG/TIFF | JPEG | JPEG changes colors and edges, which we measure |
| Law and mill spec as separate data | One hard-coded table | Policy changes often; the law rarely does. Separating them = no code change |
| Background chosen by experiment | Assume black | Parboiled is amber; black may hide blackened grains |
| System signs **with** the grader | "Replaces the grader" | It measures only some defects |

### ADRs (docs/adr/)
- `001-measure-grain-by-grain.md`: CV per grain instead of asking an LLM (step 6 brings the number)
- `002-area-as-weight.md`: area as a proxy for weight, checked on a scale
- `003-when-in-doubt-drop-one-type.md`: in doubt, drop one Type; the grader reviews
- `004-law-and-mill-policy-as-data.md`: legal table and mill spec are separate config
- `005-scan-background.md`: written **after** the background experiment (can come in step 2)

## Out of scope
- Any code, dependencies, Docker, DB, API.
- Detecting the "by hand" defects listed above.

## Tasks
**Repo (together)**
- [ ] Decide public repo name
- [ ] Create `api/` and `web/` (with `.gitkeep`)
- [ ] Update CLAUDE.md: parboiled rice, 3/4 of class **minimum** length, two rule sets, layout
- [ ] README: what it does / does NOT do, defects, legal table, mill spec, protocol, baseline time
- [ ] ADRs 001-004

**Real world (you)**
- [ ] Download IN 6/2009 and IN 2/2012 from SISLEGIS; copy the parboiled polished table exactly
- [ ] Ask the grader: class + `CLASS_MIN_MM`; definition of "barba branca"; does broken 4.5% include quirera?
- [ ] Time the grader on one sample -> "before" number
- [ ] Background experiment with ~30 grains (black / blue / white)
- [ ] Ask the mill for authorization to photograph samples
- [ ] Tell the tech lead: rice is parboiled, scope proposal above

**Privacy:** producer name, lot and invoice number never enter the repo.

## How we test it
- The grader reads the tables, definitions and protocol and says what is wrong.
- If nothing is corrected, ask again about the class, minimum length and barba branca.

## Done when
README has the official parboiled table, the mill spec, the protocol, the timed baseline;
ADRs 001-004 committed; background experiment done or scheduled.

## Concepts to learn
- **Requirements discovery:** a domain detail (parboiled) can invalidate a whole design. Find it before coding.
- **Separate mechanism from policy:** the pipeline measures; tables judge.
- **Spike / experiment before decision:** test the background cheaply instead of guessing.
- **ADRs as a decision log**, including decisions made later (ADR 005).
- **Fail-safe design** and **privacy by design**.