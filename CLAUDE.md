# CLAUDE.md

## Project

**Rice Classifier AI** turns the ~20-minute manual rice grading into a photo and a report.

A 100 g sample of **parboiled polished rice** is spread on a matte background (color chosen by
experiment, see ADR 005) and scanned on a flatbed scanner. The system:

1. **Segments** each grain with OpenCV.
2. **Measures size** and labels each grain whole, broken or quirera, using the 3/4 rule from
   **IN MAPA 6/2009** (3/4 of the class **minimum** length) and the 1.60 mm sieve.
3. **Reads color** to label defects: red-streaked (rajado) and pecked/stained (picado/manchado).
4. **Converts area to weight** (the norm uses weight percentages, and the photo gives pixels).
5. **Returns the Type (Tipo)** using Annex V (parboiled polished), plus a mill spec check.
   Defects the system does not measure are entered by the grader.

**Safety rule (ADR 006):** the report gives the Type **as measured**, and a **near-limit
warning** when the measurement error could cross a Type limit. A human grader always reviews
the result. A report with a better Type than the truth and **no warning** is a **silent
dangerous report**, and it breaks the build.

**Version 2:** a model trained on grains labeled by the grader replaces the color rules.

## Working agreement (read this first)

- **Everything in English:** code, comments, commits, docs, specs, branch names.
- **The user is learning.** The user wants to take part in every step and understand it.
  - Explain every step in simple words, with a focus on **system design and architecture**:
    why it is built this way, what the alternatives were, and what the trade-offs are.
  - Use small analogies and ASCII diagrams when they help.
- **The user types the code.** Claude does NOT edit code or config files, and does NOT run
  commands that change anything. Claude sends the code and commands in the chat, and the user
  pastes them.
  - **Exception: documentation.** Claude may edit docs directly (`CLAUDE.md`, `README.md`,
    `docs/**`: specs and ADRs), then explains what changed and sends the commit command.
  - Send complete files, or very clear "replace X with Y" instructions, with the file path on top.
  - Send terminal commands one block at a time and say what each one does.
  - Claude may read files and inspect the repo to check the user's work.
- **Daily flow:**
  1. The user sends the tech lead's step for the day.
  2. Claude writes a **spec** in `docs/specs/NN-short-name.md`.
  3. The user reviews the spec and approves or asks for changes.
  4. Only then do we implement, in small pieces, each explained.
  5. Tests pass, then we commit.

## Spec template

Each spec in `docs/specs/` follows this shape. Keep it **short** (about one page): the user
reads all of it with full attention, and it saves context. Explanations, diagrams and
alternatives go in the chat, not in the spec.

```
# NN - Title
## Context, problem and goal      - why now, what is missing, what we want (a few sentences)
## Functional requirements        - numbered: what the code must do
## Non-functional requirements    - only if there are any (speed, purity, portability...)
## Business rules                 - the norm and domain rules, with exact numbers; note where
                                    we differ from the tech lead's step and why (one line)
## Acceptance criteria            - checklist of tests/checks that mean "done"
Out of scope: one line at the end.
```

## Stack

| Layer          | Choice                                              | Why |
|----------------|-----------------------------------------------------|-----|
| Language       | Python 3.12 + **uv**                                | CV and ML live in Python; uv locks versions fast |
| Vision         | OpenCV (opencv-python-headless), NumPy, SciPy       | Segment and measure in 1-2 s per photo, no GPU, no per-call cost |
| API            | FastAPI (multipart upload)                          | Popular, auto docs at `/docs` |
| Database       | PostgreSQL 17 + psycopg 3                           | Stores reports, photos and per-defect numbers |
| Tests          | pytest + FastAPI TestClient                         | Synthetic photos generated in tests |
| Eval           | Own script with a ground-truth set, runs in CI      | Measures correct Type and dangerous reports |
| Model (v2)     | PyTorch + torchvision to train, ONNX Runtime to serve | Small Docker image, no PyTorch in production |
| Baseline       | A vision LLM via OpenRouter                         | Shows with numbers why "just send it to an LLM" is not enough |
| Frontend       | Next.js 16 + Tailwind                               | Deploys to Vercel with zero config |
| Local / CI     | Docker Compose + GitHub Actions                     | One command for Postgres; tests + eval on every push |
| Deploy         | Railway (API), Neon (Postgres), Vercel (web)        | No servers to manage, about US$5/month |

## Architecture (initial proposal, to refine in specs)

```
 [Scanner image] --> [Next.js web] --HTTP multipart--> [FastAPI API]
                                                          |
                         +--------------------------------+
                         v
            classifier/ (pure Python, no web, no DB)
            segmentation -> measurement -> color -> weight -> grading (norm table)
                         |
                         v
                 [PostgreSQL]  <-- other projects (e.g. purchasing) can read reports
```

Principles:
- **The core is pure.** The `classifier` package knows nothing about HTTP or databases.
  It takes an image and settings and returns a result. That makes it easy to test, and
  the rules can later be replaced by the v2 model without touching the API.
- **The norm is data, not if-statements.** Tolerance tables from IN MAPA 6/2009 live in one
  versioned config or module, and each table has its own tests.
- **Two rule sets:** the legal table (Annex V -> Type) and the mill spec (PASS/FAIL per defect)
  are separate data. The pipeline only measures; the tables judge.
- **Measured vs manual:** each percentage carries its source. A missing column gives
  INCOMPLETE, never an assumed 0%.
- **Size first, then defect:** each grain gets a size label and a defect label, independently.
- **Thin layers around the core:** API (FastAPI) -> service -> classifier / repository (DB).
- **Honest and warned:** numbers are reported as measured; uncertainty becomes a near-limit
  warning for the grader, never a silently worse Type (ADR 006).

Layout (follows the tech lead's guide, with English names; it grows step by step, so don't
create empty folders early). See spec 02 for the guide-name -> our-name mapping.

```
api/                # the Python project (uv); run uv commands from here
  pyproject.toml    # deps, pytest and ruff config (no build system: a simple app, not a package)
  uv.lock           # exact versions; commit it
  generate.py       # synthetic grain images for tests        (later step)
  classify.py       # the pure core: image -> Type            (later step)
  app.py            # FastAPI app, only HTTP                  (later step)
  eval/             # eval script; eval/photos/ is never committed
  tests/
docs/specs/         # one spec per step
docs/adr/           # architecture decision records
web/                # Next.js frontend (later step)
```
When `classify.py` grows, split it into a package (segmentation, measurement, color, weight,
grading) instead of creating that structure early.

## Domain glossary (PT-BR -> EN)

- **Tipo** -> Type (grade 1 to 5, or "Fora de Tipo" = out of type)
- **Laudo** -> report (the grading result)
- **Classificador** -> grader (the human expert)
- **Inteiro** -> whole grain (length >= 3/4 of the class minimum length; longo fino = 6.00 mm)
- **Quebrado** -> broken grain (length < 3/4 of the class minimum, retained on the 1.60 mm sieve)
- **Quirera** -> small fragment (passes the 1.60 mm round-hole sieve)
- **Rajado** -> red-streaked (red line along the grain) · **Picado** -> pecked (weevil, black point)
- **Manchado** -> stained (parboiled: dark yellow/brown at base/germ)
- **Ardido** -> fermented · **Danificado** -> damaged · **Não gelatinizado** -> non-gelatinized
- **Parboilizado** -> parboiled · **Marinheiro** -> hulled grain left in milled rice
- **Gabarito** -> ground truth / answer key (used by the eval)

Before hard-coding any threshold from the norm, quote the exact rule in the spec so
the user can check it against the official text.

## Conventions

- **Commits:** Conventional Commits in English (`feat:`, `fix:`, `test:`, `docs:`, `chore:`,
  `refactor:`). Small commits, one idea each.
- **Branches:** `step/NN-short-name` per daily step, merged into `main`.
- **Python:** type hints everywhere, `ruff` for lint and format, small pure functions,
  units in names (`length_mm`, `area_px`).
- **Tests:** every norm rule has a test; synthetic images are generated in tests
  (no large binary fixtures in git unless needed for the eval set).
- **Secrets:** never commit `.env`. Keep `.env.example` up to date.
- **Eval in CI:** any dangerous report (predicted Type better than the truth) fails the build.