# Hands-on step 1: CAPTAIN's static toy problem in prioritizr

Issue #4. A pipeline check before the larger steps: rebuild the static
problem from CAPTAIN v3's `examples/static_prioritization.py` in prioritizr,
solve it exactly, and score every plan in both tools. See
`docs/design/03_comparison.md` section 7 and ADR 0002.

## Problem

CAPTAIN's toy dataset: 58,315 valid cells (0.1 by 0.04 degree grid), 30
species. The static example protects exactly n = 5,831 cells (10%) and
scores a plan x (1 = protected) with

```text
R(x) = sum_s w_s min(h_s.x, t P_s) / P_s / sum_s (w_s t)  -  c.x / sum(c)
```

where h_s is the population of species s per cell, P_s its total, t = 0.1
the protection target, w_s a threat weight from the species' initial Red
List class (1, 2, 4, 8, 16 for LC to CR), and c CAPTAIN's cost layer.
The first term is the weighted share of targets met, the second a soft cost
penalty. `export_problem.py` checks that this matches CAPTAIN's internal
reward for both trained plans.

## Mapping onto prioritizr

Write y_s for species s's shortfall as a fraction of its target. Then the
first term is `1 - sum_s w_s y_s / sum_s w_s`, so maximising R is the same
as minimising

```text
sum_s w_s y_s  +  (sum_s w_s / sum(c)) c.x     subject to sum x = n
```

which in prioritizr 9.0.1 is:

| CAPTAIN | prioritizr |
|---|---|
| Weighted share of target met | `add_min_shortfall_objective()` with `add_relative_targets(0.1)` and `add_feature_weights(w)` |
| Budget of n cells | planning-unit cost 1, `budget = n` |
| Exactly n cells (not at most) | `add_linear_constraints(threshold = n, sense = "=", data = pu)` |
| Soft cost penalty c.x / sum(c) | `add_linear_penalties(penalty = sum(w) / sum(c), data = cost)` |
| Protect or not | `add_binary_decisions()` |

So R(x) = 1 - objective / sum(w), and the two problems have the same optimal
plans. Choices and caveats:

- CAPTAIN's cost is in the objective, not a constraint, so it maps to a
  linear penalty, not to prioritizr's planning-unit cost. Using it as the
  planning-unit cost with a cost budget would be a different problem.
- The equality constraint is strictly not needed here: 36,449 cells have
  zero cost, so any plan with fewer than n cells can be padded at no loss.
  It is kept so the feasible sets are identical.
- Targets are relative to each species' total over all valid cells, which
  is CAPTAIN's P_s.
- Both tools are scored with prioritizr's `eval_target_coverage_summary()`,
  `eval_feature_representation_summary()` and `eval_n_summary()`; the cost
  share is summed from the cost layer.

## Run

Inputs: CAPTAIN v3.0.0rc1 source, the toy data (`captain3example_data`, link
in CAPTAIN's `docs/quickstart.md`) and the trained 40- and 150-epoch weights
from the review run (`docs/design/review-notes/captain_code.md` section 10,
steps 5 to 6b). Training is not seed-reproducible, so the weights are taken
as fixed inputs rather than retrained.

```bash
# Python environment (from the repo root)
cd analyses
export UV_PROJECT_ENVIRONMENT="$PWD/../local-data/venv-analyses"
uv sync --frozen

R=../local-data/2026-11-27-review
uv run --frozen python -I 01-static-toy/export_problem.py \
  --captain-src $R/src/captain3 \
  --data-dir $R/data/toy/captain3example_data \
  --out ../local-data/01-static-toy

# prioritizr with Gurobi at gap = 0 (ADR 0003); about 1 minute in all
Rscript 01-static-toy/solve_prioritizr.R ../local-data/01-static-toy
```

Optional open-source check (ADR 0003): add `--milp highs` to the Python
call (exact MILP in `highspy`, `--milp-time` seconds, default 600) and
`--highs --time-limit=1800` to the R call (a HiGHS solve in prioritizr next
to Gurobi). Expect each to run to its time limit.

Outputs in `local-data/01-static-toy/` (not committed: the toy data have
no stated licence, see `docs/design/05_data_licences.md`): `pu.tif`, `cost.tif`, `features.tif` (one band per
species), `species.csv`, `plan_*.tif`, `scores_python.csv`,
`scores_prioritizr.csv`, `manifest.json`, `manifest_prioritizr.json`,
`sessionInfo_prioritizr.txt`.

## Results

Run 2026-11-30, WSL2, 16 cores, no GPU. CAPTAIN v3.0.0rc1 (`5a9183f`),
torch 2.10.0 CPU, R 4.6.1, prioritizr 9.0.1, Gurobi 13.0.3, R package `highs`
1.14.0.2 and highspy 1.16.0. Budget 5,831 cells in every plan.

| Plan | Reward | Species at 10% target | Cost share | Time |
|---|---|---|---|---|
| CAPTAIN, 40 epochs | 0.7393 | 15/30 | 0 | 0.6 s inference |
| CAPTAIN, 150 epochs | 0.9342 | 21/30 | 0.0005 | 0.8 s inference |
| Random cells (seed 1) | 0.8849 | 10/30 | 0.099 | 0 s |
| Greedy marginal gain | 0.9896 | 30/30 | 0.010 | 1 s |
| prioritizr, Gurobi, `gap = 0` | **1.0000**, proven optimal | 30/30 | 0 | 7 s |
| Check: prioritizr, HiGHS, `gap = 0` | 0.999992 | 25/30 | 0 | 1,800 s limit, not proven |
| Check: Python MILP, HiGHS, `gap = 0` | 0.999996 | 28/30 | 0 | 600 s limit, gap 3.9e-6 |

Training times for the two CAPTAIN plans (121 s and 385 s) are in
`docs/design/01_captain_review.md` section 5; the weights were reused here.

Pipeline checks:

1. **The mapping is exact.** For every plan, the reward computed from
   prioritizr's `eval_*_summary()` output equals the Python reward to
   within 2e-16, and the prioritizr plans score the same in Python. For
   the Gurobi plan, `1 - objective / sum(w)` also gives 1.0.
2. **CAPTAIN's internal reward** for both trained plans equals our Python
   reward (asserted in `export_problem.py`).
3. **The file interface works**: GeoTIFF on CAPTAIN's own grid (EPSG:4326,
   800 by 500 cells), float64 so no precision is lost, NA outside the 58,315
   valid cells.

Findings:

- **The exact optimum is 1.0, not 0.9999.** All 30 species can reach their
  10% target using only zero-cost cells, so the best possible plan pays no
  cost at all. The review's 0.9999 came from a 1e-4 gap. This corrects the
  number in `docs/design/01_captain_review.md` section 5.
- On this problem CAPTAIN's plans meet 15 and 21 of 30 targets, against 30
  for the optimum and for greedy; the 40-epoch plan scores below random.
  Still one dataset, CAPTAIN's own default settings, and a static problem
  that is not CAPTAIN's design target (`docs/design/03_comparison.md`
  section 7).
- **Solver choice matters a lot.** Gurobi proves the optimum in seconds;
  HiGHS gets within 1e-5 but cannot prove it in 30 minutes. This is the
  evidence behind ADR 0003.
- The problem has many optimal plans (36,449 zero-cost cells), so the
  particular cells chosen by the optimum mean little; only the score does.

Earlier outputs with the HiGHS checks are kept in
`local-data/01-static-toy-highs-check/`.

Reproduction (2026-11-30, workstation: Ubuntu 26.04, 24 cores, Gurobi
13.0.3 with an academic licence): rerun into
`local-data/01-static-toy-repro/`. Every plan raster is byte-identical and
Gurobi again proves the optimum of 1.0 (4 s). In that first run, though,
`features.tif` differed from the laptop's in 4 cells of one species (band
29, up to 48 population units), which moved the `captain150` and `random`
rewards by about 3e-6. Seven further exports on the workstation, with 8,
16, 48 and the default number of threads, all matched the laptop exactly,
so this is a rare run-to-run variation in building the population layers,
not a machine difference. The odd run was the only one made while GPU
training was also running. No reported number changes.
