# 07 - API: one sample, several scans, one report

## Context, problem and goal

The core (`classify.py` + `norm.py`) works but only runs from the terminal. Goal: an HTTP API
where the operator sends all the scans of one 100 g sample and gets **one** report back. The
API refuses a scan with too many grains side by side, saying **which** scan to spread again,
and stores every report in Postgres.

## Functional requirements

1. `POST /reports` (multipart): `photos` (1 or more image files), `px_per_mm` (number),
   optional `sample_weight_g`, optional `manual` (JSON with the grader's columns).
   Returns the report: grain count, measured % and manual % (each with its source), Type,
   `near_limit`, missing columns, per-scan summary (grains, clump %), and the stored `id`.
2. The grains of **all** scans are joined, and the % are computed **once** over the total area.
3. Any scan with clumps > 5% of its area → **422**, naming the scan: "spread the grains and
   scan again". Nothing is stored.
4. A file that is not an image → **400**, naming the file.
5. Each report is stored in a `reports` table: `id`, `created_at timestamptz`,
   `sample_weight_g`, `n_grains`, `measured jsonb`, `manual jsonb`, `type text`,
   `near_limit text[]`, `scans jsonb` (per-scan summary), `confirmed_by text` (empty until the
   grader signs), `protocol_version text`.
6. `docker compose up -d` (in `api/`) starts Postgres 17. The table is created from
   `api/db/schema.sql` on the first start.

## Non-functional requirements

- **Thin layers:** `app.py` only speaks HTTP. `classify.py` gets a pure `grade_scans()` that
  joins the scans and raises a `ClumpedScanError`. `db.py` (the repository) only stores.
- Tests don't need Postgres: the app gets its repository through a FastAPI **dependency**, and
  the tests swap in an in-memory fake. One extra test uses the real database, and it is
  skipped when `DATABASE_URL` is not set.
- `DATABASE_URL` comes from the environment (`.env`, never committed; `.env.example` updated).
- Scan file names are used in error messages but **not stored** (they may contain a lot or
  producer name).

## Business rules

- The report belongs to the **sample**, not the scan: join the grains, compute once. Never
  average Types (two scans at 9% and 1% are 5% together, whatever their Types say).
- Manual columns missing → the Type is **INCOMPLETE** (stored like that; the grader completes
  it later).
- Differences from the tech lead: English names (`api.py` → `app.py`, `/laudos` → `/reports`,
  `px_mm` → `px_per_mm`, `fotos` → `photos`). `near_limit` instead of `fronteira` (ADR 006).
  The grader's `manual` columns are accepted. Measured and manual are stored separately.
  The repository is injected so tests run without a database. File names are not stored.

## Acceptance criteria

- [x] two scans → one report whose grain count ≈ the sum of both ground truths (± 8)
- [x] a scan with touching grains → 422 with its file name; nothing stored
- [x] a file that is not an image → 400 with its file name
- [x] without `manual` → Type INCOMPLETE, listing the missing columns; with it → a Type
- [x] the report is stored (fake repository in the tests; a real row in `reports` by hand)
- [x] tried by hand with `curl` (Swagger `/docs` shows a list of files as text boxes, so it
      can't upload them): 2 spread scans → a report; 1 touching scan → 422
- [x] ruff clean, all tests pass (114)

## Results

- By hand, 2 synthetic scans (259 + 260 grains, truth 520) → one report of 512 grains;
  broken+quirera 8.61% → Type 3, no warning. Touching scan → 422 (11.8% clumps). 2 rows stored.
- Real 300 dpi scan (`teste-airscan.png`, dark cloth) → **422, 92% clumps**: the grains touch in
  chains, so whole regions become one blob. The dark background separates well; the spreading
  does not. A 100 g sample is about 5000 grains, so 300-400 per scan means 13+ scans: decide the
  protocol (bigger tray or a subsample, ask the grader) before the 600 dpi test.

Out of scope: the grader confirming a report, reading dpi from the file (ADR 007), auth, deploy.
