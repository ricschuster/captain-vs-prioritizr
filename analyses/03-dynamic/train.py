"""Train one CAPTAIN policy on the toy dynamic problem (issue #8).

Usage:
  python train.py --captain-src SRC --data-dir DATA --out DIR --seed S
                  [--epochs 600] [--ckpt-every 50] [--device cuda|cpu]
                  [--workers 1]

The episode runner is CAPTAIN's own (`captain_example.load()`), and the
training loop follows the example's `main()` (examples/train_policy.py,
lines 352 to 442) with the same trainer settings. Differences, none of
which change the trained weights: no per-epoch plots, weights also saved
every `--ckpt-every` epochs, and a manifest.json with the ADR 0002 point 6
and ADR 0004 point 4 fields.

Outputs in DIR: global_log.tsv, trained_weights.npy (last epoch),
weights_epoch<NNNN>.npy, reward_over_training.png, manifest.json.
Run one GPU job at a time (ADR 0004).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import torch  # noqa: E402

import captain_example  # noqa: E402
import manifest  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--captain-src", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--epochs", type=int, default=600)
    ap.add_argument("--ckpt-every", type=int, default=50)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--workers", type=int, default=1, help="CPU only")
    a = ap.parse_args()

    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    ex = captain_example.load(a.captain_src, a.data_dir, seed=a.seed, device=a.device)
    cn = ex.cn

    # As in the example: one runner on the GPU (perturbations run in
    # series), `workers` runners in a process pool on the CPU.
    n_runners = 1 if a.device.startswith("cuda") else a.workers
    runners = [ex.create_episode_runner() for _ in range(n_runners)]
    episode = runners[0]
    print(f"device {a.device}, seed {a.seed}, {a.epochs} epochs, "
          f"{episode.env.n_cells} cells, {episode.env.n_species} species", flush=True)

    trainer = cn.EvolStrategiesTrainer(
        runners,
        initial_coeffs=episode.policy.get_flat_weights(),
        scheduler=cn.LearningScheduler(initial_alpha=captain_example.INITIAL_ALPHA,
                                       initial_sigma=captain_example.INITIAL_SIGMA),
        epsilon_reward=captain_example.EPSILON_REWARD,
        n_perturbations=ex.N_PERTURBATIONS,
        seed=a.seed,
        advantage_normalization=ex.ADVANTAGE_NORMALIZATION,
    )
    trainer.load_reward_calibration(ex.CALIBRATION_FILE, verbose=True)
    logger = cn.algorithms.TrainingLogger(
        trainer=trainer, episode=episode, results_dir=out,
        log_file="global_log.tsv", weights_file="trained_weights.npy",
        plot_freq=10**9,
    )

    t_start = time.time()
    for epoch in range(a.epochs):
        t0 = time.time()
        avg_reward, summary = trainer.train_epoch()
        logger.log_epoch(epoch, avg_reward, summary, time.time() - t0)
        if a.ckpt_every and (epoch + 1) % a.ckpt_every == 0:
            np.save(out / f"weights_epoch{epoch + 1:04d}.npy", trainer.get_weights())
    train_s = time.time() - t_start
    print(f"training done in {train_s:.1f} s", flush=True)

    manifest.write_manifest(
        out / "manifest.json", kind="training", device=a.device, seed=a.seed,
        epochs=a.epochs, checkpoint_every=a.ckpt_every,
        n_parallel_workers=n_runners,
        scheduler={"initial_alpha": captain_example.INITIAL_ALPHA,
                   "initial_sigma": captain_example.INITIAL_SIGMA},
        epsilon_reward=captain_example.EPSILON_REWARD,
        calibration_multipliers=json.loads(Path(ex.CALIBRATION_FILE).read_text()),
        train_wall_s=round(train_s, 1), final_weights=str(logger.weights_path),
        **captain_example.settings(ex),
    )
    cn.plots.plot_rl_rewards(logger.log_path, title=f"Reward over training (seed {a.seed})",
                             outfile=out / "reward_over_training.png",
                             reward_col="avg_reward")
    trainer.close()


if __name__ == "__main__":
    main()
