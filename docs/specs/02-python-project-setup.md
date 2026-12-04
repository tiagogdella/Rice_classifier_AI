# 02 - Python project with uv, OpenCV and pytest

## Goal
Create the Python project skeleton in `api/` with pinned dependencies, so that
`uv sync` installs everything from zero, OpenCV imports, and `uv run pytest` passes.

## Context
- First step with code. Every later step (synthetic images, classifier, API, eval) runs
  inside this project.
- Machine state (2026-12-04): Python 3.12.3 installed; `uv` not installed.
- The tech lead's step pins exact versions (checked: all exist on PyPI).
- The scanner is on its way; no real images are needed for this step.

## Design

### What uv does
```
 pyproject.toml          what we WANT   ("fastapi==0.165.0", "pytest" for dev)
       │ uv add / uv lock
       v
 uv.lock                 what we GOT    (every package + sub-dependency, exact version + hash)
       │ uv sync
       v
 .venv/                  the installed environment (never committed, rebuilt from uv.lock)
```
`pyproject.toml` and `uv.lock` are committed; `.venv/` is not. Anyone (CI, Docker, a new
laptop) runs `uv sync` and gets the **same** environment.

### Layout after this step
```
Rice_classifier_AI/
  .gitignore              # repo-wide: .venv/, __pycache__/, caches, .env, eval/photos/
  CLAUDE.md  README.md  docs/
  api/                    # the Python project (later: web/ for Next.js)
    pyproject.toml        # deps + [tool.pytest.ini_options] + [tool.ruff]
    uv.lock
    .python-version       # 3.12
    eval/                 # empty for now (.gitkeep); eval script comes later
    tests/
      test_smoke.py       # imports every main dependency
```

### Files that later steps will add (names in English)
| Tech lead's name | Our name | What it is |
|---|---|---|
| `gerar.py` | `generate.py` | synthetic grain images for tests |
| `classificar.py` | `classify.py` | the pure core: image -> measurements -> Type |
| `api.py` | `app.py` | FastAPI app (only HTTP, calls `classify`) |
| `eval/avaliar.py` | `eval/evaluate.py` | eval against the ground truth |
| `tests/test_laudo.py` | `tests/test_report.py` | report tests |
| `eval/fotos/` | `eval/photos/` | real scans, never committed |

## Decisions
| Decision | Alternatives | Why |
|---|---|---|
| **Follow the tech lead's layout** (`api/` with flat modules) | CLAUDE.md's `src/rice_classifier/` packages | Later steps map 1:1 to the tech lead's guide. We split `classify.py` into a package when it grows (evolve the structure when it hurts, not before). |
| **English file names** | Portuguese names from the guide | CLAUDE.md rule: everything in English. The table above maps them. |
| `app.py`, not `api.py` | `api.py` inside `api/` | `api/api.py` reads badly and invites the `No module named 'api'` confusion. |
| `opencv-python-headless` | `opencv-python` | No GUI libs: smaller, works in Docker. Never install both: they fight over `cv2`. |
| Exact pins (`==`) for the tech lead's deps | Ranges (`>=`) | Same versions as the guide; `uv.lock` pins sub-deps too. Upgrades are deliberate commits. |
| `pythonpath = ["."]` in pytest config | Install the project as a package | Simplest way for tests to import modules at the `api/` root. |
| **A smoke test** (`test_smoke.py`) | Run pytest with zero tests | With zero tests pytest exits with code **5** ("no tests collected"), which CI treats as a failure. The smoke test also automates the guide's "imports work" check. |
| Add `ruff` (dev) | No linter yet | CLAUDE.md convention; cheapest to add on day one. |
| One `.gitignore` at the repo root | One per folder | One place for ignore rules; `web/` will add its own later if needed. |
| Install uv with the official script | `pip install uv`, apt | Official, installs a standalone binary in `~/.local/bin`. We read the script's source before running it. |

## Out of scope
- Any classifier code, FastAPI app, database, Docker, CI.
- The `src/` package layout (revisit when `classify.py` grows).

## Tasks
1. [x] Branch `step/02-python-project-setup`
2. [x] Install uv; check `uv --version` (0.13.12)
3. [x] `uv init --python 3.12` in `api/`; clean up what it generated (see note)
4. [x] Add dependencies (pinned versions from the guide)
5. [x] Add dev dependencies: pytest, httpx, ruff (0.17.6)
6. [x] `pyproject.toml`: `[tool.pytest.ini_options]` and `[tool.ruff]`
7. [x] `.gitignore` at the repo root
8. [x] `api/eval/.gitkeep` and `api/tests/test_smoke.py`
9. [ ] Checks pass (below), then commit
10. [x] Update CLAUDE.md layout to match this step

**Note (uv 0.13):** `uv init` no longer creates `main.py`; it creates an installable package
`src/api/` with a `[build-system]`, a `readme` entry and the git author's e-mail. We removed
`src/`, and rewrote `pyproject.toml` with no build system (a simple app), no readme and no
e-mail (public repo). Lesson: tools change defaults between versions; read what they generate.

## How we test it
- `uv run python -c "import cv2, numpy, scipy, fastapi; print(cv2.__version__)"` prints `5.1.0`.
- `uv run pytest` -> all tests pass (exit code 0).
- `uv run ruff check .` -> no errors.
- **From zero:** delete `.venv/`, run `uv sync`, run `uv run pytest` again -> passes.
  This proves the lock file alone rebuilds the environment.
- `git status` does not show `.venv/` or `__pycache__/`.

## Done when
The project installs from zero with `uv sync` and `uv run pytest` passes.

## Concepts to learn
- **Reproducible builds:** manifest (`pyproject.toml`) vs lock file (`uv.lock`) vs environment
  (`.venv/`). Commit the first two, rebuild the third.
- **Virtual environments:** each project has its own packages, isolated from the system Python.
- **Dependency vs dev dependency:** what production needs vs what only developers and CI need.
  Smaller production image.
- **Smoke test:** the cheapest test that proves the system starts at all.
- **Exit codes as contracts:** CI decides pass/fail by the exit code, not by reading the output.
- **Follow the guide vs ideal design:** deviating has a cost in every later step; choose
  deviations on purpose (English names) and defer others (package layout).
