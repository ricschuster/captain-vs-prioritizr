# 06 Dynamic test design

Status: proposed, 2026-11-30; run plan and owner decisions updated the
same day for GPU training (ADR 0004). Design note for issue #6; the build
and runs are issue #8. Follows `03_comparison.md` section 7 (step 3) and
ADRs 0002 and 0004.
CAPTAIN file references are to `captain3` at tag `v3.0.0rc1`.

## Question

In CAPTAIN's own simulator, does a learned CAPTAIN policy do better than an
exact prioritizr solve that is re-run at each decision step with the same
current state ("rolling horizon")? First with v3's deterministic
simulator, then with random disturbance events that are revealed over time,
which is where adaptive policies could have an edge.

This is the comparison `03_comparison.md` section 7 calls "the key one": it
separates "learned policy" from "access to fresh data", which S22's Marxan
baseline confounded.

## Setting

CAPTAIN v3's toy dynamic pipeline as shipped, since it is the only dataset
with all of v3's dynamic inputs (SDMs present and future, traits,
disturbance, cost): 58,315 cells, 30 species, 50 time steps, 5,831 cells
(10%) protected at up to 1,000 per step, one feature update per step, so
protection is complete after 6 steps (`examples/train_policy.py`, lines
68 to 76 and 322 to 326). Rewards as shipped: `CalcRewardExtRisk` with
threat weights `[1, 0, -8, -16, -32]` plus `CalcRewardPersistentCost`,
weights `[1, 1]`, calibration from `calibrate_rewards.py`, computed once
and fixed for every policy. The toy data have no stated licence
(`05_data_licences.md`), so inputs and outputs stay in `local-data/`, and
only scores and figures are published.

## Policies

Every policy protects exactly 5,831 cells, at most 1,000 per step, in the
same simulator with the same reward settings.

| Policy | What it does |
|---|---|
| `captain` | Trained `PolicyNetwork`, last-epoch weights (CAPTAIN's default) |
| `rh_rep` | Rolling-horizon prioritizr, representation: at each step, min shortfall on current populations (below) |
| `rh_loss` | Rolling-horizon prioritizr, avoided loss: at each step, maximise threat-weighted carrying capacity saved (below) |
| `rh_loss_now` | Deterministic case only: `rh_loss` with current layers instead of end-of-horizon ones |
| `oneshot` | `rh_rep` solved once at t = 0 for all 5,831 cells, then released 1,000 per step in rank order |
| `greedy` | Each step, top 1,000 cells by threat-weighted population share per unit cost (S22's greedy rule) |
| `random` | Each step, 1,000 random unprotected cells (seeded) |
| `none` | No protection |

The two prioritizr formulations, at decision step t with protected set P:

- **`rh_rep`**: the step 1 mapping applied to the current state. Features
  are current populations `h_t[s, x]`, with relative targets of 0.1 of each
  species' current total and feature weights from its current risk class
  (1, 2, 4, 8, 16 for LC to CR). Add `add_linear_penalties()` on the
  current cost, lock in P with `add_locked_in_constraints()`, and set the
  budget to `|P| + n_t` cells. This mirrors CAPTAIN's
  `CalcRewardProtectedPopulation`, not the reward it is trained on.
- **`rh_loss`**: aimed at the simulator's one mechanism. Protection removes
  disturbance in a cell (`captain/environment/bioenv.py`, lines 396 to
  404), so the carrying capacity it saves for species s in cell x is
  `k_s * SDM[s, x] * sensitivity_s * d[x]`. Use these amounts as features
  with risk-class weights, `add_max_utility_objective()` and a budget of
  `n_t` new cells. Use SDM and disturbance at the end of the horizon in the
  deterministic case, which v3 knows in advance, and current values in the
  stochastic case. In the deterministic case also run `rh_loss_now`, the
  same formulation on current layers, so the report shows how much the
  known future is worth to prioritizr. In the stochastic case the two are
  the same policy.

Neither prioritizr formulation optimises CAPTAIN's extinction-risk reward
directly; that reward is nonlinear in the dynamics. They are the
formulations a prioritizr user would write. If both lose, that is a real
result about what prioritizr can express, and worth reporting.

Information: every policy reads the same true simulated state. v3 has no
observation error. CAPTAIN sees per-cell aggregates of that state
(`captain/agents/feature_extractor.py`), while prioritizr sees it per
species. That is the normal input of each tool, not an advantage to
correct for. In the deterministic case CAPTAIN also gets the future
implicitly, because it is trained on the same single episode it is scored
on.

## Metrics

Scored per policy, per run:

1. CAPTAIN's own total reward and its two terms (extinction risk, cost),
   from the same `Rewards` object for every policy.
2. Species per risk class at steps 0, 6 and 50.
3. Target attainment over time: the number of species with at least 10% of
   their current population in protected cells, at every step.
4. Total cost of the protected set.
5. Run time: CAPTAIN calibration and training wall time; prioritizr build
   and solve time per step; whole-episode time for each policy.

All are logged by a thin wrapper around CAPTAIN's `Rewards` object, which
delegates `calc_reward(env)` to the original and records metrics 2 and 3.
No CAPTAIN code is modified (ADR 0002).

## Runs, seeds and solver

- CAPTAIN trains on the workstation's RTX 3090 (ADR 0004): 0.6 to 0.7 s
  per epoch, so about 1.8 min per 150-epoch run with 6 perturbations,
  against about 20 s per epoch on the laptop CPU
  (`local-data/03-dynamic-timing/README.md`). Runs go one at a time on the
  card. All reported CAPTAIN runs use the GPU; CPU and GPU runs with the
  same seed differ, so they are never mixed.
- On the GPU, training is reproducible from its seed: a rerun of seed 1
  matched the earlier run exactly over 150 epochs. The CPU drift in
  `review-notes/captain_code.md` section 5.2 comes from multiple pool
  workers, which the GPU path does not use. Spread across seeds is
  therefore real run-to-run variation, not noise in the setup.
- Seeds: train 10 independent runs per CAPTAIN variant at 150 epochs, seeds
  1 to 10 (about 18 min), and report each run, the median and the range.
  The earlier plan of 3 seeds was set by CPU time.
- Epochs: training reward over 150 epochs flattens after about epoch 75 but
  is still creeping up (5 GPU seeds, mean of epochs 125 to 149 better than
  100 to 124 by 0.01 to 0.13). Before the comparison runs, train 3 seeds at 600
  epochs (about 7 min each). If their evaluation reward beats the 150-epoch
  runs, use the longer setting for all CAPTAIN runs, so CAPTAIN is not
  handicapped by short training.
- prioritizr: Gurobi, `gap = 0`, 600 s time limit per step (ADR 0003).
  Record status and gap at each step, and report any solve that stops at
  the time limit.
- Manifest per run as in ADR 0002 point 6, including the CAPTAIN commit,
  epochs, seeds, calibration multipliers and solver settings, and the
  device fields of ADR 0004 point 4.
- CPU check (ADR 0004 point 5): train 3 seeds on CPU with the final
  settings and score them on the same evaluation episodes as the GPU runs.
  Report it as a side result: it backs the device choice on evaluation, not
  only training reward, and gives readers without an NVIDIA GPU runs they
  can repeat approximately.

## Python to R

ADR 0002 point 4. Policies are Python objects with CAPTAIN's
`get_actions(obs, constraint_mask, n_cells)` signature, which is all
`EpisodeRunner.run_episode()` calls (`captain/algorithms/episode.py`, lines
113 to 200), so they plug in unchanged. The rolling-horizon policies hold a
reference to the env. At each decision they:

1. write the current features, cost and protected mask as GeoTIFF;
2. run `Rscript solve_step.R`;
3. read back a plan GeoTIFF and return the indices of the new cells.

There are 6 decisions per episode. At roughly 1 s of R start-up plus
seconds of solving per decision, the overhead is negligible. Switch to a
long-lived R process, or to `write_problem()` with a Python solve, only if
per-step overhead exceeds 20% of episode time in the stochastic runs; that
switch needs a new ADR.

## Deterministic first, then stochastic

**Deterministic.** This needs one episode per policy, and one per
trained seed for `captain`. Expectation, stated in advance: with known futures and no
observation error, adaptivity cannot help by construction, so `oneshot`
should match the rolling-horizon policies. Any gap between `captain` and
`rh_*` measures the quality of the learned policy and of each formulation,
not adaptivity.

**Stochastic.** v3's `StochasticSpatialData` is not usable as shipped. Its
`update()` calls `reset()` first, so each step's events last one step and
the future-layer drift is discarded (`captain/data/spatial_data.py`, lines
308 to 371). It is only used in `examples/plot_input_data.py`. We will
write our own subclass in `analyses/`:

- Keep the base `SpatialData.update()` drift.
- Then add persistent disturbance events: spatially coherent patches (via
  `pyperlin`, already a CAPTAIN dependency) with intensity weighted by the
  existing disturbance layer.
- Draw from a seeded `torch.Generator`, reseeded on `reset()` from a
  per-episode seed.

Events are unknown before they happen and visible in the state after.
Train `captain` on training seeds, which needs the per-episode reseeding.
Evaluate every policy on the same 20 held-out seeds (common random
numbers) and report means and paired differences. `oneshot` uses only the
t = 0 state, while the rolling-horizon policies re-solve after each step's
events. Event rate and size will be set in a short pilot, so that events
move at least one species' risk class in most episodes without wiping out
the grid, and then fixed before any comparison run.

## Out of scope here

- Multi-period MILP with known trajectories (`03_comparison.md` section 3,
  point 2). It is a natural third prioritizr policy for the deterministic
  case, but needs a linearised population model; noted for #10.
- Regional agents, edge effects, connectivity rewards and the advanced
  example.
- CAPTAIN v1's stochastic simulator. It has a different code base and
  needs a separate install; reconsider only if our stochastic subclass
  turns out to be an unfair stand-in.

## Owner decisions (2026-11-30)

1. Compute budget: 10 seeds per CAPTAIN variant, with epochs (150 or 600)
   set by the convergence check, plus the 3-seed CPU check. On the GPU
   that is about 18 to 70 min of training per variant, plus about 20 min
   for the check. One CAPTAIN reward setting, as shipped.
2. `rh_loss` uses end-of-horizon layers in the deterministic case, and
   `rh_loss_now` with current layers runs beside it. The open future
   prioritizr gets there is then measured, not just stated.
