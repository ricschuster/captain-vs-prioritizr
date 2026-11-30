# 0002 Analysis stack: Python for CAPTAIN, R for prioritizr, files between

## Status

Accepted (2026-11-30). Solver choice in point 2 superseded by
`0003-gurobi-default-solver.md` (Gurobi default, HiGHS optional check).
CPU-only torch in point 1 superseded for CAPTAIN training by
`0004-gpu-training-for-captain.md` (CUDA torch on the workstation GPU).

## Context

The hands-on comparison (`docs/design/03_comparison.md` section 7) needs
CAPTAIN v3 (Python, PyTorch) and prioritizr (R) on the same problems, in
three steps: a static rebuild of CAPTAIN's toy problem, a static published
case (Canada 30x30 or Madagascar), and a dynamic test in CAPTAIN's simulator
with a rolling-horizon prioritizr re-solve as a baseline policy.

Constraints:

- CAPTAIN is CC BY-NC-ND 4.0, distributed as a git tag, not on PyPI under its
  import name, and pulls CUDA torch by default
  (`docs/design/review-notes/captain_code.md` sections 2 and 5).
- The review already used a working setup: Python 3.12 venv with CPU-only
  torch for CAPTAIN, system R with prioritizr and several solvers. Its
  results (static benchmark) must stay reproducible.
- Benchmark results depend on solver settings (prioritizr's default
  `gap = 0.1`) and on CAPTAIN's seeds and epochs, so versions and settings
  must be recorded with every result.
- Data licences are not yet checked, so derived data cannot be committed.

## Decision

1. **Python for CAPTAIN and the simulator loop.** Python 3.12, managed with
   `uv`, CPU-only torch 2.10.0, CAPTAIN v3 installed from the public
   `captain3` repository at tag `v3.0.0rc1` (commit `5a9183f`), unmodified.
   `highspy` for any MILP solved in Python. The environment is declared in a
   `pyproject.toml` with a committed `uv.lock` under `analyses/`, added with
   the first hands-on script.
2. **R for prioritizr.** R 4.6 with prioritizr 9.0.1 from CRAN. HiGHS is the
   reference solver (open source, so anyone can rerun results); Gurobi is
   used as a cross-check and for speed. All benchmark solves use `gap = 0`
   unless a result states otherwise.
3. **Files between the two, no in-process bridge.** Rasters as GeoTIFF,
   tabular data (species traits, per-feature results) as CSV, plans as
   single-band GeoTIFF (1 = selected; for CAPTAIN also the step of
   protection). No `reticulate` or `rpy2`.
4. **Dynamic loop.** Python drives CAPTAIN's simulator; at each step it
   writes the current state to files and calls an R script with `Rscript`
   that returns the next selection. If per-step R start-up becomes the
   bottleneck, switch to a long-lived R process or export the compiled
   problem with `write_problem()` and solve in Python; record that change in
   a new ADR.
5. **Layout.** Scripts in `analyses/<step>/` (one folder per hands-on step,
   with a README giving the commands). Inputs and outputs in the gitignored
   `local-data/`, never committed until data licences are checked.
6. **Provenance.** Each run writes a small manifest next to its outputs:
   package versions (`sessionInfo()`, `uv pip freeze`), solver and gap,
   CAPTAIN seed and epochs, and run time.
7. **Write-ups stay in Markdown** under `docs/design/`, as now. Quarto only
   if a write-up needs executed code or figures inline; that would be a new
   ADR.

## Consequences

- Each tool runs in its native environment, so neither is handicapped by a
  bridge, and every hand-off between them is a file that can be inspected.
- The two-way evaluation in `03_comparison.md` section 4 (each tool scores
  the other's plan) falls out of the file interface with no extra code.
- Reproducing a run needs both a Python and an R setup; `CONTRIBUTING.md`
  Setup documents both.
- The dynamic loop pays R start-up cost on every step (about a second; small
  next to a solve at `gap = 0`). Point 4 gives the way out.
- CAPTAIN code is never vendored or modified, which keeps us inside its
  licence as far as we can tell (not legal advice; see
  `docs/design/01_captain_review.md` section 4).
- CI stays docs-only: the analyses need torch, solvers and unlicensed data,
  so they are run locally and their manifests are the record.
- The review-phase scripts in `analyses/review-runs/` stay as they are; they
  predate this ADR and are documented in their own README.
