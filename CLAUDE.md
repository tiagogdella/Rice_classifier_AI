# CLAUDE.md

## Project

**Rice Classifier AI** turns the 15-minute manual rice grading into a photo and a report.

A 100 g rice sample is spread over a black background and scanned on a flatbed scanner.
The system:

1. **Segments** each grain with OpenCV.
2. **Measures length** and classifies each grain as whole, broken or "quirera" (small fragment)
   using the 3/4 rule from **IN MAPA 6/2009** (the Brazilian rice grading standard).
3. **Reads color** to detect defects: chalky (gessado), stained (manchado) and pecked (picado).
4. **Converts area to weight** (the norm uses weight percentages, and the photo gives pixels).
5. **Returns the Type (Tipo)** using the norm's table.

**Safety rule:** when in doubt, the report goes **down** one Type, never up.
A human grader always reviews the result.
A report that gives a better Type than the truth is a **dangerous report** and breaks the build.

**Version 2:** a model trained on grains labeled by the grader replaces the color rules.

## Working agreement (read this first)

- **Everything in English:** code, comments, commits, docs, specs, branch names.
- **The user is learning.** The user wants to take part in every step and understand it.
  - Explain every step in simple words, with a focus on **system design and architecture**:
    why it is built this way, what the alternatives were, and what the trade-offs are.
  - Use small analogies and ASCII diagrams when they help.
- **The user types everything.** By default, Claude does NOT edit files or run commands.
  Claude sends the code and commands in the chat, and the user pastes them.
  - Send complete files, or very clear "replace X with Y" instructions, with the file path on top.
  - Send terminal commands one block at a time and say what each one does.
  - Claude may read files and inspect the repo to check the user's work.
- **Daily flow:**
  1. The user sends the tech lead's step for the day.
  2. Claude writes a **spec** in `docs/specs/NN-short-name.md` (sent in chat for the user to create).
  3. The user reviews the spec and approves or asks for changes.
  4. Only then do we implement, in small pieces, each explained.
  5. Tests pass, then we commit.

## Spec template

Each spec in `docs/specs/` follows this shape:

```
# NN - Title
## Goal            - what we want, in 1-3 sentences
## Context         - why now, what it depends on
## Design          - components, data flow, diagram if useful
## Decisions       - choice made, alternatives considered, trade-off
## Out of scope    - what we are NOT doing in this step
## Tasks           - small ordered checklist
## How we test it  - tests and eval checks
## Concepts to learn - system design / architecture ideas this step teaches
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
- **Thin layers around the core:** API (FastAPI) -> service -> classifier / repository (DB).
- **Conservative by design:** every uncertainty margin pushes the Type down.

Planned layout (it will grow step by step, so don't create empty folders early):

```
src/rice_classifier/
  classifier/     # segmentation, measurement, color, weight, grading
  api/            # FastAPI app and routes
  db/             # psycopg access, SQL migrations
eval/             # ground-truth set + eval script
tests/
docs/specs/       # one spec per step
web/              # Next.js frontend
```

## Domain glossary (PT-BR -> EN)

- **Tipo** -> Type (grade 1 to 5, or "Fora de Tipo" = out of type)
- **Laudo** -> report (the grading result)
- **Classificador** -> grader (the human expert)
- **Inteiro** -> whole grain (length >= 3/4 of the average whole grain length)
- **Quebrado** -> broken grain (length < 3/4)
- **Quirera** -> small fragments (in the norm, defined by sieve size; we will define the
  pixel or mm threshold in a spec and check it against the norm)
- **Gessado** -> chalky · **Manchado** -> stained/spotted · **Picado** -> pecked (insect damage)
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