# 06 Dynamic test design

Status: proposed, 2026-11-30; run plan and owner decisions updated the
same day for GPU training (ADR 0004); amended the same day with
cost-aware prioritizr policies (see "Amendment" at the end). Design note for issue #6; the build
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
| `rh_rep_hc`, `oneshot_hc` | Amendment: `rh_rep` and `oneshot` with each cell priced at its mean cost over the rest of the horizon |
| `rh_loss_hc`, `rh_loss_now_c` | Amendment: `rh_loss` with a cost penalty (horizon cost), and `rh_loss_now` with one (current cost) |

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
- Seeds: train 10 independent runs per CAPTAIN variant at 600 epochs, seeds
  1 to 10 (about 64 min), and report each run, the median and the range.
  The earlier plan of 3 seeds was set by CPU time.
- Epochs: 600. Training reward over 150 epochs flattens after about epoch
  75 but is still creeping up (5 GPU seeds, mean of epochs 125 to 149 better
  than 100 to 124 by 0.01 to 0.13), so 3 seeds were trained at 600 epochs
  and scored on evaluation episodes against their own epoch-150 weights
  (see "Convergence check" below). 600 beat 150 on all 3 seeds, so all
  CAPTAIN runs use 600 epochs and CAPTAIN is not handicapped by short
  training.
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

## Convergence check (2026-11-30)

Outputs in `local-data/04-convergence-check/` (README there). Its
scripts are now the committed code in `analyses/03-dynamic/`:
`reward_logger.py` is the reward-logging wrapper described under Metrics,
`evaluate.py` scores trained weights on evaluation episodes (seeds 1001 to
1050 here), and `train.py` saves weights every 50 epochs. The check ran
from a local copy of CAPTAIN's training example; `train.py` reproduces
it byte for byte without one (see that folder's README). Seeds 1 to 3 were trained at 600 epochs on the
RTX 3090. Their first 150 epochs are byte-identical to the earlier
150-epoch runs of the same seeds, so the comparison is paired.

| Seed | 150 epochs | 600 epochs | Gain |
|---|---|---|---|
| 1 | -7.1626 | -7.1573 | +0.0053 |
| 2 | -7.1567 | -7.1560 | +0.0007 |
| 3 | -7.2722 | -7.2536 | +0.0186 |

Evaluation reward is CAPTAIN's calibrated total (higher is better).

- 600 beats 150 on all 3 seeds, but the gain is small and lies entirely in
  the cost term: extinction risk and risk-class counts at step 50 are the
  same. One species moving between two risk classes is worth about 0.1.
- Seed matters more than epochs: seeds 1 and 2 sit about 0.1 above seeds
  3 to 5 on the extinction-risk term, a split fixed by epoch 150.
- Training effectively stops between epochs 250 and 450. The learning rate
  decays by 1% per epoch to a floor of 1e-4
  (`captain/algorithms/scheduler.py`, lines 48 and 85), and seed 3's
  weights do not change after epoch 300: its perturbations give equal
  rewards, so the z-scored advantages are all zero
  (`captain/algorithms/evolution_train.py`, line 53).
- The deterministic simulator has no randomness in an episode apart from
  1e-7 tie-break noise (`captain/agents/policy_network.py`, lines 186 and
  251), which never changed the cells chosen: all 50 evaluation episodes
  give the same result for each policy. One episode per policy is enough in
  the deterministic case; evaluation seeds matter only for the stochastic
  subclass.
- CAPTAIN overwrites its saved weights every epoch
  (`captain/algorithms/train_utils.py`, line 163), so checkpoints need our
  own training loop (`analyses/03-dynamic/train.py`); CAPTAIN itself is
  unchanged.

GPU time was about 22 min in all.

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
   for the check. One CAPTAIN reward setting, as shipped. Convergence
   check done: 600 epochs (about 64 min per variant).
2. `rh_loss` uses end-of-horizon layers in the deterministic case, and
   `rh_loss_now` with current layers runs beside it. The open future
   prioritizr gets there is then measured, not just stated.

## Amendment: cost-aware prioritizr policies (2026-11-30)

Owner decision after the first run of all policies in the deterministic
case (one episode each; CAPTAIN is seed 1 of the convergence check).
Outputs in `local-data/03-dynamic/smoke*/`.

### Why

1. **The extinction-risk term barely tells policies apart here.**
   `CalcRewardExtRisk` rewards each step's change in threat-weighted
   counts per risk class (`captain/agents/rewards.py`, lines 177 to 182),
   so over an episode it telescopes to the weighted counts at step 50
   minus those at step 0. Every policy that protects 5,831 cells,
   `random` included, ends at the same weighted count (-55, against -84
   for `none`) and the same term (-7.1254). Only `rh_loss` and
   `rh_loss_now` differ. For every other policy, the total reward ranks
   them by the cost term alone.
2. **As specified, the prioritizr policies are blind to the cost that is
   scored.** `CalcRewardPersistentCost` charges the current cost of the
   protected set at every step, after the cost layer has been updated
   (`rewards.py`, lines 101 to 105). The toy cost layer rises over time:
   `oneshot`'s step-0 plan costs 0 at step 0 and 3,578 at step 50.
   `rh_rep` and `oneshot` price cells at the current cost only, and
   `rh_loss` has no cost term at all. CAPTAIN, trained on the same single
   episode it is scored on, learns which cells stay cheap.

So the specified prioritizr policies lose for a reason a prioritizr user
would fix, not because of anything the tool cannot express.

### What changes

Four policies are added. The original seven stay, so the effect of the
change is measured rather than assumed.

- **`rh_rep_hc`, `oneshot_hc`**: as `rh_rep` and `oneshot`, but each
  cell's cost is its mean cost over the steps a cell protected now would
  pay for (after updates t + 1 to 50, from a copy of CAPTAIN's cost layer
  advanced with its own `update()`). The penalty stays sum(w) / C, with C
  now the total of that mean over cells. With a constant cost layer this
  is exactly the original policy.
- **`rh_loss_hc`**: `rh_loss` (end-of-horizon layers) plus a linear
  penalty U / C on the horizon-mean cost, where U is the total weighted
  utility over all cells and C the total cost. The objective is then
  utility share minus cost share, the balance of step 1's mapping.
- **`rh_loss_now_c`**: `rh_loss_now` (current layers) plus the same
  penalty on the current cost, so each loss variant uses one view of
  time.

The cost-aware variants are the primary prioritizr policies in the
report. The cost layer's drift is part of v3's known future in both the
deterministic and the stochastic case (our stochastic subclass adds only
disturbance events), so horizon cost is available to prioritizr in both.

### First results (deterministic, one episode per policy)

| Policy | Total | Ext. risk | Cost | Weighted count t50 | Targets met t50 |
|---|---|---|---|---|---|
| `captain` (seed 1) | -7.157 | -7.125 | -0.032 | -55 | 15 |
| `greedy` | -7.347 | -7.125 | -0.221 | -55 | 20 |
| `oneshot_hc` | -7.714 | -7.125 | -0.589 | -55 | 25 |
| `rh_rep_hc` | -8.053 | -7.125 | -0.927 | -55 | 27 |
| `rh_rep` | -9.086 | -7.125 | -1.961 | -55 | 26 |
| `oneshot` | -9.490 | -7.125 | -2.365 | -55 | 28 |
| `none` | -9.956 | -9.956 | 0 | -84 | 0 |
| `rh_loss_hc` | -10.128 | **-5.564** | -4.564 | **-39** | 14 |
| `rh_loss` | -10.561 | **-5.564** | -4.998 | **-39** | 13 |
| `random` | -11.161 | -7.125 | -4.036 | -55 | 28 |
| `rh_loss_now_c` | -11.682 | -6.442 | -5.240 | -48 | 14 |
| `rh_loss_now` | -13.344 | -6.442 | -6.902 | -48 | 14 |

Every prioritizr step solve was optimal at gap 0, in 4 to 13 s each
including R start-up. These are first results: the reported comparison
uses CAPTAIN's 10 seeds.

- Horizon cost closes about half of the representation policies' gap
  (`oneshot` -9.49 to -7.71, `rh_rep` -9.09 to -8.05), but CAPTAIN and
  `greedy` still pay less. The representation policies spend budget on
  meeting targets (25 to 27 species against CAPTAIN's 15), which the
  scored reward does not value.
- The avoided-loss policies give the best biodiversity outcome of any
  policy: weighted count -39 at step 50 against -55 for CAPTAIN and all
  others, and the extinction-risk term improves by 1.56. Knowing the
  future is worth part of that (`rh_loss_now*` reach -48). They lose
  overall on cost: the cells they pick end at the cost layer's maximum,
  and the U / C penalty changes the step-6 cost (2,459 to 1,853) but not
  the outcome.
- So the ranking depends on how the reward trades risk against cost,
  which CAPTAIN's calibration fixes (multipliers 2.928 and 0.570). One
  penalty per formulation does not show that trade-off.

### Open question for the owner

A sweep of the cost penalty for `rh_loss_hc` (and `rh_rep_hc`) would
trace each formulation's risk-cost frontier and show where CAPTAIN sits
on it. That is a change to the run plan, so it needs a decision before
the reported runs.
