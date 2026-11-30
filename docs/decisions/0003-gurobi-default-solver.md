# 0003 Gurobi as the default solver, HiGHS as an optional check

## Status

Accepted (2026-11-30). Supersedes the solver choice in point 2 of
`0002-analysis-stack.md`; the rest of ADR 0002 stands.

## Context

ADR 0002 made HiGHS the reference solver, so that anyone could rerun
results with open-source tools, and used Gurobi only as a cross-check. On
the first hands-on problem (CAPTAIN's static toy problem, 58,315 binary
cells, issue #4), HiGHS at `gap = 0` did not prove optimality within 10
minutes in Python or 30 minutes in prioritizr. The project owner has a
Gurobi licence, and Gurobi is the solver the prioritizr team uses by default
in practice.

## Decision

1. **Gurobi is the default solver** for every exact solve in this project:
   `add_gurobi_solver()` in prioritizr, at `gap = 0` for benchmarks, as
   before.
2. **HiGHS stays as an optional check**, off by default and switched on per
   run (an argument or flag in each analysis script). Use it when a result
   should be shown to be reproducible without a commercial licence.
3. Manifests record which solver produced each result, its version, gap
   setting and final gap.

## Consequences

- Faster solves, so `gap = 0` is practical on the larger steps (#7, #8).
- Rerunning the default path needs a Gurobi licence (free academic licences
  exist). The HiGHS option keeps an open-source route, possibly with a time
  limit and a reported gap rather than proven optimality.
- Python-side exact solves, if needed, are a cross-check of prioritizr, not
  the reference; scripts that use `highspy` keep it behind an option.
