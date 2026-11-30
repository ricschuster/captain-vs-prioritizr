# Hands-on step 3: dynamic comparison (CAPTAIN side)

Issue #8, design in `docs/design/06_dynamic_test.md`. This folder holds the
CAPTAIN training and evaluation code for CAPTAIN v3's toy dynamic problem.
The rolling-horizon prioritizr policies and the `Rscript` step solver come
next and will live here too.

## Files

| File | What it is |
|---|---|
| `captain_example.py` | Loads CAPTAIN's own `examples/train_policy.py` from a v3.0.0rc1 checkout (SHA-256 checked) and sets its data folder, seed and device. Its `create_episode_runner()` is the toy dynamic problem as shipped. |
| `train.py` | Trains one policy with CAPTAIN's Evolution Strategies trainer and the example's settings. Saves weights every 50 epochs and writes a manifest. |
| `evaluate.py` | Scores trained weights on evaluation episodes, with per-step metrics from `reward_logger.py`. |
| `reward_logger.py` | `LoggingRewards`: wraps CAPTAIN's `Rewards`, delegates every call (the reward is unchanged) and records, per step, the reward terms, species per risk class, species at 10% of their current population protected, protected cells and the current cost of the protected set. |
| `manifest.py` | Run manifests: CAPTAIN version and commit, device, GPU, driver, torch and CUDA build (ADR 0002 point 6, ADR 0004 point 4). |

### Why there is no copy of CAPTAIN's training script

CAPTAIN v3 is licensed CC BY-NC-ND 4.0 (`captain3:README.md`, "License"),
and this repo is public under GPL-3.0, so it carries no CAPTAIN code,
edited or not. `captain_example.py` runs the unmodified example file from
the local checkout and changes only module settings after it loads. The
training loop in `train.py` is ours and follows the example's `main()`
(`examples/train_policy.py`, lines 352 to 442) with the same trainer
settings (`initial_alpha` 0.05, `initial_sigma` 0.3, `epsilon_reward`
0.75, 6 perturbations, z-scored advantages). It differs only in what it
writes: no per-epoch plots, extra checkpoints, a manifest. It also ignores
the example's `N_EPOCHS` (20) and `SEED` (123) in favour of `--epochs` and
`--seed`.

## Run

Inputs: the CAPTAIN v3.0.0rc1 source and toy data from the review
(`CONTRIBUTING.md`, Setup), including `reward_calibration.json` in the
data folder (extinction_risk 2.928, cost 0.570). Reported runs use the GPU
venv (ADR 0004); call its python directly, never `uv sync` inside it.

```bash
# from the repo root
PY=local-data/venv-gpu/bin/python
R=local-data/2026-11-27-review
ARGS="--captain-src $R/src/captain3 --data-dir $R/data/toy/captain3example_data"
export MPLBACKEND=Agg

# One training run: about 6.4 min on the RTX 3090 for 600 epochs.
# Run GPU jobs one at a time (ADR 0004).
$PY -u analyses/03-dynamic/train.py $ARGS --seed 1 \
  --out local-data/03-dynamic/captain/s1

# Score trained weights (one episode each: the simulator is deterministic)
$PY -u analyses/03-dynamic/evaluate.py $ARGS --out local-data/03-dynamic/eval \
  captain_s1=local-data/03-dynamic/captain/s1/trained_weights.npy
```

`train.py` options: `--epochs` (default 600, the owner decision in
`06_dynamic_test.md`), `--ckpt-every` (default 50), `--device`
(default `cuda` if available), `--workers` (CPU runs only).
`evaluate.py` options: `--seed0` (default 1001) and `--n` (default 1)
evaluation seeds, `--device`.

Training outputs: `global_log.tsv`, `trained_weights.npy` (last epoch),
`weights_epoch<NNNN>.npy`, `reward_over_training.png`, `manifest.json`.
Evaluation outputs: `episodes.csv`, `steps.csv`, `summary.csv`,
`manifest.json`. All stay in `local-data/` (the toy data have no stated
licence, `docs/design/05_data_licences.md`).

## Check against the convergence check

This code replaces the local scripts of the 600-epoch convergence check
(`local-data/04-convergence-check/`, which used an edited local copy of
the example). Checked on the workstation (RTX 3090, driver 580.178.04,
torch 2.10.0+cu128) on 2026-11-30:

- `train.py --seed 1 --epochs 50`: `weights_epoch0050.npy` is
  byte-identical to the convergence run's, and `global_log.tsv` matches
  row for row (32.5 s of training).
- `evaluate.py` on the 600-epoch weights of seeds 1 and 3: every column
  of `summary.csv` equals the convergence check's (rewards -7.157336 and
  -7.253616).
- Nothing is written into the CAPTAIN checkout or the data folder.
