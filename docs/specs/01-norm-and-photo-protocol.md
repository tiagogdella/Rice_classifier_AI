# 01 - Understand the norm and write the photo protocol (parboiled polished rice)

## Goal
Before any code, write down the rules the system must follow for **parboiled polished rice**.
Deliver an initial README with the defects, the official Type table, the mill's internal spec,
the photo protocol, today's manual grading time, and 4 short ADRs.

## Context
- The mill processes **parboiled rice** ("arroz parboilizado"): soaked and steamed in the husk,
  so the starch gelatinizes and the grain becomes **amber and translucent**.
- Legal basis: **IN MAPA nº 6/2009**, Annex I (definitions and procedure) and **Annex V**
  (parboiled polished Type table).
- **IN nº 2/2012** amends IN 6/2009 but does **not** change Annex V. It rewrites Annexes II and
  III (paddy rice) and clarifies the pecked rule (see below). No newer federal rule was found
  (search done 2026-12-03).
- Source used: IDR-Paraná PDF copies of both norms (downloaded 2026-12-04).
  Official reference: D.O.U. 18/02/2009, Seção 1.
- Percentages are **by weight**, over a working sample of at least **100 g**.
- The tech lead's original step assumed polished (white) rice. The parboiled changes
  must be shared with the tech lead.

## Design

### Two rule sets: law vs mill policy
```
           measured or entered % per defect
                          |
          +---------------+---------------+
          v                               v
  [Legal grading]                  [Mill spec check]
  Annex V -> Type 1..5             mill limits -> PASS/FAIL per defect
  or Out of Type                   (can change anytime)
```
Both are **data** (config), not code. The pipeline never knows which table is used.

### Where each number comes from
```
 photo ──> pipeline ──> broken, quirera, rajado, picado/manchado   (source: MEASURED)
                                  │
 grader form ─────────────────────┤  all other Annex V columns     (source: MANUAL)
                                  v
                 grading(table, percentages) ──> Type 1..5 / Out of Type
                 any column missing ──> INCOMPLETE (never assume 0%)
```
Each percentage carries its source (`measured` or `manual`) so the report shows who measured what.

### Process order: broken first, then defects
The grader first separates the sample **by size** (quirera on the 1.60 mm sieve, then whole vs
broken), and only then looks for defects inside each portion (art. 36 §§ 2-6). The pipeline
follows the same order:
```
 grains ──> 1. size:   whole | broken | quirera        (length / width)
        └─> 2. defect: none | rajado | picado/manchado  (color / shape; most severe wins)
```
Size and defect are **independent labels**: a pecked grain can also be chipped and broken.
"One defect per grain" applies to the defect label only.

### Official table - IN 6/2009, Annex V (parboiled polished, max % by weight)
Copied from the annex; decimal comma written as dot.

| Type | Foreign matter & impurities | Moldy, fermented & blackened | Non-gelatinized | Damaged | Red-streaked | Pecked or stained | Total broken + quirera | Quirera (max) |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.05 | 0.20 | 20.00 | 0.50 | 1.00 | 1.75 | 4.50 | 0.40 |
| 2 | 0.10 | 0.40 | 25.00 | 1.00 | 1.50 | 3.00 | 7.00 | 0.50 |
| 3 | 0.15 | 0.60 | 35.00 | 1.50 | 2.00 | 4.50 | 9.00 | 0.75 |
| 4 | 0.20 | 0.80 | 45.00 | 2.00 | 3.00 | 6.00 | 11.00 | 1.00 |
| 5 | 0.25 | 1.00 | 55.00 | 3.00 | 4.00 | 8.00 | 15.00 | 1.25 |

Above Type 5 in any column -> **Out of Type**. Annex V notes, each one alone -> **Out of Type**:
1. Non-parboiled grains (não parboilizado) > **0.30%**.
2. Hulled grains (marinheiro) > **5 grains per 1000 g**.

### Exact rules we will code (quoted from IN 6/2009, Annex I, art. 2)
- **Whole (XXIV):** "comprimento igual ou superior às ¾ (três quartas) partes do comprimento
  mínimo da classe que predomina".
- **Broken (XXX):** "comprimento inferior às ¾ [...] do comprimento mínimo da classe que predomina
  e que ficar retido na peneira de furos circulares de 1,60 mm".
- **Quirera (XLII):** "o fragmento de arroz que vazar na peneira de furos circulares de 1,60 mm".
- **Class minimum (art. 5 § 3):** longo fino and longo = **6.00 mm**; médio = 5.00 mm;
  curto: whole if ≥ 3.74 mm.
- **Rajado (XXXI):** "qualquer ponto ou estria vermelha ou preta, destoante da variedade predominante".
- **Picado ou manchado (XXVIII):** "mancha escura ou esbranquiçada, perfurações ou avarias provocadas
  por pragas ou outros agentes, desde que visíveis a olho nu, bem como as manchas escuras provenientes
  de processo de fermentação em menos de ¼ da área do grão".
  - (a, as amended by IN 2/2012) pin-prick holes ("alfinetadas" or "peck") are **not** a defect,
    "mesmo quando ocorrer mais de uma perfuração no grão".
  - (b) in parboiled, stained = "coloração amarelo-escura a marrom, na base ou região do germe,
    devido à ação de alta temperatura".
- **Non-gelatinized (XXVI):** "totalmente opaco sob a luz polarizada". Measured by **counting**
  opaque grains in 5 subsamples of 50 grains under polarized light (art. 35 § 6 V).
- **One defect per grain (art. 36 § 6 III b):** if a grain has two or more defects, the most
  severe wins, in this order: moldy > fermented & blackened > damaged > red-streaked >
  pecked or stained > non-gelatinized.

### What the grader says (2026-12-04)
- **Picado:** the grain pecked by the weevil ("bicudinho"); a small **black point**, sometimes
  with a tiny chip.
- **Rajado:** a **red line inside the grain**, running **along its length**; after polishing,
  the grain looks slightly reddish.
- So a black point -> picado; a red line -> rajado. Signals: color (black vs red), spot shape
  (compact vs long and thin), direction (along the grain's long axis).
- Picado and manchado share one column, so confusing them does not change the Type;
  rajado vs picado **must** be separated.
- **Barba branca** does not apply to parboiled rice: removed.

### Derived parameters
- `CLASS_MIN_MM` = **6.00 mm** (grader confirmed class **longo fino**, 2026-12-04).
- Broken threshold: `0.75 * CLASS_MIN_MM` (6.00 mm -> **4.50 mm**).
- Quirera: a grain passes a 1.60 mm round hole when its cross-section fits, so we model it as
  **width < 1.60 mm** (thickness is not visible in a top view; we check this model against a
  real sieve in a later step).

### v1 scope
| Defect | v1 | Signal in the image |
|---|---|---|
| Broken (quebrado) | **Measured** | Length (mm) |
| Quirera | **Measured** | Width (mm) |
| Red-streaked (rajado) | **Measured** | Red, long thin line along the grain's length; grain slightly reddish |
| Pecked or stained (picado/manchado) | **Measured** | Picado: small compact black point, sometimes a tiny chip. Manchado: dark yellow/brown at base/germ |
| Non-gelatinized | **Manual** (experiment: polarizing film) | Needs polarized light |
| Moldy, fermented & blackened | Manual | - |
| Damaged (danificado) | Manual | - |
| Foreign matter, non-parboiled, marinheiro | Manual | - |

**Build order:** broken + quirera first (geometry only, the strongest signal), then rajado and
picado/manchado (color).

### Mill internal spec (% by weight, max)
| Defect | Max % | v1 |
|---|---|---|
| Broken (**excluding** quirera) | 4.5 | Measured |
| Pecked + stained | 1.75 | Measured |
| Red-streaked (rajados) | 1.0 | Measured |
| Fermented (ardidos) | 0.2 | Manual |
| Damaged (danificados) | 0.5 | Manual |

Note: the mill counts broken **without** quirera, while the law's Type 1 counts broken + quirera
≤ 4.50. A sample can pass the mill spec and still be legal Type 2.

### Photo protocol (draft - background pending experiment)
1. Quarter down to ~100 g. **Weigh and write it down.**
2. Spread grains **without touching** on a matte background (color: see experiment).
3. Put a **10 mm white square** in a corner (scale check: ≈ 236 px at 600 dpi).
4. Flatbed scanner, **600 dpi**, color, **lossless (PNG/TIFF), never JPEG**.
5. ~5,000 grains per 100 g -> ~800-1,000 per A4 -> **5-6 scans per sample**, one report.

**Background experiment:** scan the same ~30 grains (good, broken, quirera, rajado, picado,
manchado) on **matte black, matte blue and matte white**. Pick the background where every class
is visibly separable. Record it in ADR 005.

**First test (2026-12-04, phone photos, ~300 grains, black fabric vs white paper):**
- Black: very high grain/background contrast; brown/orange stains clearly visible.
  Problem: fabric texture and glitter add noise.
- White: low contrast at grain edges; translucent parboiled grains look darker because the
  white shows through them; paper lines and faint shadows.
- Provisional choice: **smooth matte black** (ADR 005, status Proposed). The blackened-grain risk
  is low because blackened grains are manual in v1.
- Not final: phone + JPEG, touching grains, textured fabric. Confirm with one 600 dpi PNG scan
  of spread grains on smooth matte black (cardstock or EVA foam), blue as a backup.

**Polarizing film experiment (optional, later):** a polarizing sheet under and over the grains
on the scanner; check if non-gelatinized grains look opaque like on the grader's equipment.

### Area as weight
`defect weight % ≈ defect area / total area` (assumes near-constant thickness).
Checked on a scale in a later step.

## Decisions
| Decision | Alternatives | Why |
|---|---|---|
| Flatbed scanner | Handheld phone | Fixed scale and even light |
| Lossless PNG/TIFF | JPEG | JPEG changes colors and edges, which we measure |
| Law and mill spec as separate data | One hard-coded table | Policy changes often; the law rarely does |
| Size first, then defect (two labels) | One label per grain | Follows the norm's procedure; a grain can be broken and pecked |
| Non-gelatinized is manual in v1 | Guess from opacity in normal light | The norm uses polarized light; a different method gives different numbers |
| Missing column -> INCOMPLETE | Assume 0% | Assuming 0% can give a better Type than the truth (dangerous report) |
| Each % carries its source | Only the number | The report must show what the system measured vs the grader |
| Background chosen by experiment | Assume black | Parboiled is amber; test before choosing |
| System signs **with** the grader | "Replaces the grader" | It measures only some defects |

### ADRs (docs/adr/)
- `001-measure-grain-by-grain.md`: CV per grain instead of asking an LLM
- `002-area-as-weight.md`: area as a proxy for weight, checked on a scale
- `003-when-in-doubt-drop-one-type.md`: in doubt, drop one Type; the grader reviews
- `004-law-and-mill-policy-as-data.md`: legal table and mill spec are separate config
- `005-scan-background.md`: smooth matte black, status **Proposed** until confirmed on a scan

## Out of scope
- Any code, dependencies, Docker, DB, API.
- Detecting the manual defects listed above.
- Empty folders for future layers (they appear in the step that needs them).

## Tasks
**Repo (together)**
- [x] Branch `step/01-norm-and-photo-protocol`
- [x] Official Annex V table in this spec
- [x] Picado vs rajado definitions from the grader; barba branca removed
- [x] Repo name: `Rice_classifier_AI` (GitHub: tiagogdella/Rice_classifier_AI)
- [x] Update CLAUDE.md: parboiled polished, class minimum length, two rule sets, sources
- [x] README: what it does / does NOT do, defects, legal table, mill spec, protocol, baseline time
- [x] ADRs 001-004, plus ADR 005 as Proposed

**Real world (you)**
- [x] Ask the grader: class -> longo fino, `CLASS_MIN_MM` = 6.00 mm
- [x] Time the grader on one sample -> **about 20 minutes**
- [x] First background test (phone photos, black vs white) -> provisional black
- [x] Tell the tech lead: rice is parboiled, v1 scope above
- [x] Flatbed scanner: bought (2026-12-04), waiting for delivery
- [ ] Confirm the background with one 600 dpi PNG scan on smooth matte black (blue as backup)
- [ ] Ask the grader: does the mill have a polarizer? How is non-gelatinized checked today?
- [ ] Ask the mill: is there a mill limit for quirera?
- [ ] Ask the mill for authorization to photograph samples

**Privacy:** producer name, lot and invoice number never enter the repo.

## How we test it
- The grader reads the tables, definitions and protocol and says what is wrong.
- Every number in the Annex V table is checked against the PDF by a second person.

## Done when
README has the official table, the mill spec, the protocol and the timed baseline;
ADRs 001-004 committed; background experiment done or scheduled.
Status 2026-12-04: all met; ADR 005 stays Proposed until the scan confirms it.

## Concepts to learn
- **Requirements discovery:** reading the norm removed a planned feature (non-gelatinized)
  before any code was written.
- **Separate mechanism from policy:** the pipeline measures; tables judge.
- **Independent dimensions:** size and defect are two labels, not one.
- **Data provenance:** every number records where it came from (measured or manual).
- **Fail-safe defaults:** missing data -> INCOMPLETE, never 0%.
- **Spike / experiment before decision:** background and polarizing film.
- **ADRs as a decision log**, including decisions made later (ADR 005).
