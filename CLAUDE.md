# CLAUDE.md

Working rules and durable context for this project. This file is loaded into
context automatically, so keep it to direction and rules, not a task list.

## Project name

captain-vs-prioritizr

## Project purpose

A learning and evaluation project: understand CAPTAIN (Conservation Area
Prioritization Through Artificial INtelligence, <https://www.captain-project.net/>),
a reinforcement-learning approach to spatial conservation prioritization, and
compare it with prioritizr (<https://prioritizr.net/>), the integer linear
programming (ILP) based R package. The owner is a prioritizr developer; the
practical question is whether CAPTAIN's ideas (or the tool itself) are worth
deeper engagement by the prioritizr team, for example through features,
interoperability, benchmarks, or collaboration. See
`docs/design/00_project_brief.md` for the full brief.

## Project status

Reviews of both tools (`docs/design/01_*`, `02_*`) and the conceptual
comparison (`03_comparison.md`) are done; the analysis stack is set
(ADR 0002). Next milestone: the hands-on comparison, starting with a static
rebuild of CAPTAIN's toy problem in prioritizr, then a published static case,
then the dynamic test in CAPTAIN's simulator. Open GitHub issues are the live
task tracker; the latest handoff in `docs/handoffs/` gives the current state.

## Scope

In scope: reading CAPTAIN's papers and source, running it, conceptual and
empirical comparison with prioritizr (problem formulation, objectives,
optimality guarantees, dynamic vs static planning, data needs, runtime,
usability), and a recommendation for the prioritizr team.

Not in scope: building a new prioritization tool, or changing prioritizr
itself in this repo (prototypes that touch prioritizr belong in a prioritizr
branch). Be fair to both tools: report CAPTAIN's strengths honestly, and
cite sources (paper, docs page, or file and line in its code) for factual
claims about either tool. Do not expand scope without a design note in
`docs/design/` or an ADR in `docs/decisions/`.

## Stack

See `docs/decisions/0002-analysis-stack.md`, `0003`, `0004` and `0005`. Python 3.12
(`uv`) for CAPTAIN v3.0.0rc1, installed unmodified from its git tag, with
CPU-only torch by default and a `cu128` group for the workstation GPU, which
runs all reported CAPTAIN training (ADR 0004), while every reported
evaluation episode runs on CPU (ADR 0005); R 4.6 with prioritizr 9.0.1
(Gurobi default solver, HiGHS only as an optional check, `gap = 0` for
benchmarks); GeoTIFF and CSV files between them, no in-process bridge.
Write-ups in Markdown. Analysis inputs and outputs live in the gitignored
`local-data/`.

## Commands

- Lint docs as CI does:
  `npx --yes markdownlint-cli $(git ls-files '*.md')` (run on tracked files
  only; `local-data/` holds third-party Markdown that fails lint).
- Environment setup for analyses: `CONTRIBUTING.md` Setup. Per-step run
  commands live in each `analyses/<step>/README.md`.

## Repo structure

- `docs/design/`: brief, review notes and comparison write-ups.
- `docs/decisions/`: ADRs.
- `docs/handoffs/`: session handoffs.

## Working rules

- Branch from `main`; one short-lived branch per change. Open a pull request
  into `main`; CI must pass before merge.
- Conventional Commits (for example `feat: ...`, `fix: ...`, `chore: ...`,
  `docs: ...`).
- No em dashes in code, comments, docs, commit messages, or user-facing text.
- Significant technical or design decisions get an ADR in `docs/decisions/`.
- Design notes live in `docs/design/`; session handoffs in `docs/handoffs/`.
- Keep changes small and focused; update docs when behaviour or design changes.
