"""Score trained CAPTAIN policies on fixed evaluation episodes.

Usage:
  python evaluate.py --captain-src SRC --data-dir DATA --out DIR
                     [--seed0 1001 --n 1] [--device cpu|cuda]
                     [--time-limit 600 --threads N --keep-step-files]
                     LABEL=WEIGHTS.npy | POLICY ...

A policy is either LABEL=WEIGHTS.npy (a trained CAPTAIN policy) or the
name of a comparison policy from policies.py (policies.NAMES), optionally
with a cost-penalty multiplier suffix such as rh_loss_hc@m4 (see
policies.make). Comparison policies replace
`runner.policy` and run through the same `run_episode()` and the same
LoggingRewards, so every policy is scored identically. The prioritizr
policies solve each step with solve_step.R (Gurobi, gap 0, --time-limit
seconds per step); their step files go in DIR/steps/.

Builds the same episode runner as training (`captain_example.load()`),
wraps its Rewards in `reward_logger.LoggingRewards`, sets the reward
calibration from the same reward_calibration.json, and runs
`EpisodeRunner.run_episode(weights)` once per evaluation seed.

v3's toy simulator is deterministic, so an evaluation seed only reseeds
the policy's tie-break generator (PolicyNetwork.gen,
captain/agents/policy_network.py lines 186 and 251). In the convergence
check, 50 evaluation seeds always gave the same plan and reward, so the
default is one episode. Evaluation seeds start at 1001 so they never
overlap the training seeds (1 to 10).

Outputs in DIR: episodes.csv (one row per policy and seed), steps.csv (per
step metrics from the wrapper), summary.csv (per policy), solves.csv (one
row per prioritizr solve), manifest.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import torch  # noqa: E402

import captain_example  # noqa: E402
import manifest  # noqa: E402
import policies  # noqa: E402
from reward_logger import LoggingRewards  # noqa: E402

TARGET_FRACTION = 0.1


class _NoFeatures:
    """Stands in for the feature extractor when a comparison policy runs.

    Comparison policies read the env directly, so CAPTAIN's feature
    extraction (`runner.feature_extractor.observe(env)`) is skipped.
    """

    def observe(self, env):
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--captain-src", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed0", type=int, default=1001)
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--device", default="cpu",
                    help="simulator device; reported evaluations use cpu, as the "
                         "GPU simulator is not bitwise reproducible (ADR 0005)")
    ap.add_argument("--time-limit", type=float, default=600.0,
                    help="seconds per prioritizr step solve")
    ap.add_argument("--threads", type=int, default=None,
                    help="Gurobi threads (default: all cores but 2)")
    ap.add_argument("--keep-step-files", action="store_true",
                    help="keep the GeoTIFF inputs of each step solve")
    ap.add_argument("policies", nargs="+",
                    help="LABEL=path/to/weights.npy or one of " + ", ".join(policies.NAMES))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    eval_seeds = list(range(a.seed0, a.seed0 + a.n))

    ex = captain_example.load(a.captain_src, a.data_dir, seed=1, device=a.device)
    runner = ex.create_episode_runner()
    runner.rewards = LoggingRewards(runner.rewards, env=runner.env,
                                    target_fraction=TARGET_FRACTION)
    calib = json.loads(Path(ex.CALIBRATION_FILE).read_text())
    runner.rewards.set_multipliers([calib[n] for n in runner.rewards.names])

    captain_policy, captain_extractor = runner.policy, runner.feature_extractor
    solver = policies.StepSolver(
        runner.env, Path(ex.DATA_DIR) / ex.COST_FILE, out / "steps",
        time_limit=a.time_limit, threads=a.threads, keep_inputs=a.keep_step_files)

    ep_rows, step_rows, solve_rows = [], [], []
    t_all = time.time()
    for spec in a.policies:
        if "=" in spec:
            label, path = spec.split("=", 1)
            w = np.load(path)
            pol = None
            runner.policy, runner.feature_extractor = captain_policy, captain_extractor
        else:
            label, path, w = spec, None, None
            pol = policies.make(spec, runner.env, solver, runner.n_steps,
                                runner.budget_manager.total_target)
            runner.policy, runner.feature_extractor = pol, _NoFeatures()
        for s in eval_seeds:
            if pol is None:
                runner.policy.gen.manual_seed(s)
            else:
                pol.reset(s)
            t0 = time.time()
            info, total = runner.run_episode(w)
            dt = time.time() - t0
            if pol is not None:
                solve_rows += [{"policy": label, "eval_seed": s, **r} for r in pol.log]
            steps = runner.rewards.steps
            by_step = {r["step"]: r for r in steps}
            mask = np.nan_to_num(info["protection_matrix"], nan=0.0) > 0
            row = {
                "policy": label, "weights": path, "eval_seed": s,
                "total_reward": total, "episode_s": round(dt, 3),
                "protected_cells": info["protected_cells"],
                "solution_hash": hashlib.sha1(np.packbits(mask).tobytes()).hexdigest()[:12],
            }
            row.update({f"raw_{k}": float(v) for k, v in
                        zip(runner.rewards.names, info["rewards"].tolist())})
            row.update({f"weighted_{k}": v for k, v in runner.rewards.weighted_terms().items()})
            last = max(by_step)
            for t in sorted({0, 6, last}):
                for k, v in by_step.get(t, {}).items():
                    if k.startswith("risk_") or k == "n_species_target_met":
                        row[f"{k}_t{t}"] = v
            row["protected_cost_t6"] = by_step[6]["protected_cost"]
            row[f"protected_cost_t{last}"] = by_step[last]["protected_cost"]
            ep_rows.append(row)
            for r in steps:
                step_rows.append({"policy": label, "eval_seed": s, **r})
        mean = np.mean([r["total_reward"] for r in ep_rows if r["policy"] == label])
        print(f"{label}: mean reward {mean:.4f}", flush=True)

    eps = pd.DataFrame(ep_rows)
    eps.to_csv(out / "episodes.csv", index=False)
    pd.DataFrame(step_rows).to_csv(out / "steps.csv", index=False)
    if solve_rows:
        solves = pd.DataFrame(solve_rows)
        solves.to_csv(out / "solves.csv", index=False)
        bad = solves[solves.status != "OPTIMAL"]
        if len(bad):
            print(f"WARNING: {len(bad)} step solves not OPTIMAL:\n{bad.to_string()}")
    g = eps.groupby("policy", sort=False)
    summ = g.total_reward.agg(["mean", "std", "min", "max", "count"])
    summ["n_distinct_solutions"] = g.solution_hash.nunique()
    for c in [c for c in eps.columns if c.startswith(("weighted_", "risk_", "n_species"))]:
        summ[c] = g[c].mean()
    summ.to_csv(out / "summary.csv")
    print(summ[["mean", "std", "min", "max", "n_distinct_solutions"]].to_string())

    manifest.write_manifest(
        out / "manifest.json", kind="evaluation", device=a.device,
        eval_seeds=eval_seeds, policies=a.policies,
        calibration_multipliers=calib, target_fraction=TARGET_FRACTION,
        solver={"name": "gurobi", "gap": 0, "time_limit": a.time_limit,
                "threads": a.threads, "script": "analyses/03-dynamic/solve_step.R"},
        eval_wall_s=round(time.time() - t_all, 1),
        **captain_example.settings(ex),
    )


if __name__ == "__main__":
    main()
