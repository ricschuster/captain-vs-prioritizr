"""Export CAPTAIN v3's static toy problem and plans as GeoTIFF and CSV for prioritizr.

Builds the environment with the unmodified ``examples/static_prioritization.py`` from a
CAPTAIN v3.0.0rc1 source checkout (only its DATA_DIR global is reassigned), runs the
trained 40- and 150-epoch policies, adds random and greedy plans (and, with
--milp highs, an exact MILP plan as an optional open-source check, ADR 0003), scores
every plan on CAPTAIN's reward and writes:

  pu.tif           planning units (1 in the 58,315 valid cells, NA elsewhere)
  cost.tif         CAPTAIN's cost layer on valid cells (0 is a real value)
  features.tif     one band per species: population h_s (static, = carrying capacity)
  species.csv      band, name, status, threat weight, total population P_s
  plan_<name>.tif  one per plan, 1 = protected, 0 = not, NA outside valid cells
  scores_python.csv, manifest.json

CAPTAIN's reward for a plan x (0/1 per cell), with t = 0.1 and exactly n cells:
  R(x) = sum_s w_s min(h_s.x, t P_s) / P_s / sum_s (w_s t)  -  c.x / sum(c)

Usage:
  python export_problem.py --captain-src DIR --data-dir DIR --out DIR
         [--weights-40 FILE] [--weights-150 FILE]
         [--milp none|highs] [--milp-gap 0] [--milp-time 600]
"""

import argparse
import importlib.util
import json
import platform
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
import rasterio

ap = argparse.ArgumentParser()
ap.add_argument("--captain-src", type=Path, required=True, help="CAPTAIN v3.0.0rc1 checkout")
ap.add_argument("--data-dir", type=Path, required=True, help="captain3example_data folder")
ap.add_argument("--out", type=Path, required=True)
ap.add_argument("--weights-40", type=Path, help="default: <data-dir>/static_p0.1_t0.1/...")
ap.add_argument("--weights-150", type=Path, help="default: <data-dir>/static_p0.1_t0.1_e150/...")
ap.add_argument("--milp", choices=["none", "highs"], default="none",
                help="optional Python MILP check (prioritizr with Gurobi is the default)")
ap.add_argument("--milp-gap", type=float, default=0.0)
ap.add_argument("--milp-time", type=float, default=600.0)
ap.add_argument("--seed", type=int, default=1, help="seed for the random plan")
args = ap.parse_args()
args.out.mkdir(parents=True, exist_ok=True)
w40 = args.weights_40 or args.data_dir / "static_p0.1_t0.1" / "trained_weights.npy"
w150 = args.weights_150 or args.data_dir / "static_p0.1_t0.1_e150" / "trained_weights.npy"

# --- Load CAPTAIN's own example, unmodified, and point it at the data -----------------
example = args.captain_src / "examples" / "static_prioritization.py"
spec = importlib.util.spec_from_file_location("static_prioritization", example)
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)
sp.DATA_DIR = args.data_dir.resolve()

ep = sp.create_episode_runner()
env = ep.env


def run_captain(weights_file):
    t0 = time.time()
    _, internal = ep.run_episode(np.load(weights_file))
    x = env.protected_cells_mask.cpu().numpy().astype(float)
    return x, float(internal), time.time() - t0


plans, internal_reward, secs = {}, {}, {}
for name, wf in [("captain40", w40), ("captain150", w150)]:
    plans[name], internal_reward[name], secs[name] = run_captain(wf)

env.reset()
h = env.h.cpu().numpy().astype(np.float64)  # (S, N)
cost = env.costs.data.cpu().numpy().mean(0).astype(np.float64)
P = h.sum(1)
status = env.ext_risk.init_status.cpu().numpy()
w = np.asarray(sp.THREAT_WEIGHTS, float)[status]
t = float(sp.PROTECTION_TARGET)
n = int(plans["captain40"].sum())
S, N = h.shape
assert (P > 0).all(), "a species with zero population would get a zero target"
assert int(plans["captain150"].sum()) == n


def reward(x):
    prot = h @ x
    pop = (w * np.minimum(prot, t * P) / P).sum() / (w * t).sum()
    c = cost @ x / cost.sum()
    return pop - c, pop, c


# --- Baselines ---------------------------------------------------------------------
rng = np.random.default_rng(args.seed)
x = np.zeros(N)
x[rng.choice(N, n, replace=False)] = 1
plans["random"], secs["random"] = x, 0.0

# Greedy: add the cells with the largest marginal reward, 1% of the budget at a time.
t0 = time.time()
x, prot, batch = np.zeros(N), np.zeros(S), max(1, n // 100)
while x.sum() < n:
    rem = np.maximum(t * P - prot, 0)
    gain = (w[:, None] / P[:, None] * np.minimum(h, rem[:, None])).sum(0) / (w * t).sum()
    gain -= cost / cost.sum()
    gain[x == 1] = -np.inf
    k = int(min(batch, n - x.sum()))
    x[np.argpartition(-gain, k)[:k]] = 1
    prot = h @ x
plans["greedy"], secs["greedy"] = x, time.time() - t0

# Optional exact MILP (HiGHS) as an open-source check:
# min c.x/C - sum_s a_s y_s ; y_s <= h_s.x ; 0 <= y_s <= t P_s ; sum x = n
milp = {"solver": None}
if args.milp == "highs":
    import highspy

    t0 = time.time()
    hs = highspy.Highs()
    hs.setOptionValue("output_flag", False)
    hs.setOptionValue("mip_rel_gap", args.milp_gap)
    hs.setOptionValue("time_limit", args.milp_time)
    inf = highspy.kHighsInf
    a = w / P / (w * t).sum()
    hs.addVars(N + S, np.zeros(N + S), np.r_[np.ones(N), t * P])
    hs.changeColsCost(N + S, np.arange(N + S), np.r_[cost / cost.sum(), -a])
    hs.changeColsIntegrality(N, np.arange(N), np.full(N, highspy.HighsVarType.kInteger))
    for s in range(S):
        nz = np.nonzero(h[s])[0]
        hs.addRow(-inf, 0.0, len(nz) + 1, np.r_[nz, N + s].astype(np.int32), np.r_[-h[s, nz], 1.0])
    hs.addRow(n, n, N, np.arange(N, dtype=np.int32), np.ones(N))
    hs.run()
    plans["milp_py"] = np.round(np.array(hs.getSolution().col_value[:N]))
    secs["milp_py"] = time.time() - t0
    # HiGHS minimises c.x/C - pop_term, so reward = -objective and no plan can
    # score more than -dual_bound.
    milp = {"solver": "HiGHS", "highspy": version("highspy"),
            "mip_rel_gap_setting": args.milp_gap, "time_limit": args.milp_time,
            "status": hs.modelStatusToString(hs.getModelStatus()),
            "final_gap": float(hs.getInfo().mip_gap),
            "best_possible_reward": -float(hs.getInfo().mip_dual_bound)}


# --- Write rasters and tables --------------------------------------------------------
rows, cols = (np.asarray(v) for v in env.sdms.coords)
with rasterio.open(args.data_dir / sp.COST_FILE) as src:
    profile = src.profile
profile.update(dtype="float64", nodata=np.nan, compress="lzw", tiled=False)
for k in ("blockxsize", "blockysize"):  # only valid for tiled output
    profile.pop(k, None)
H, W = profile["height"], profile["width"]


def grid(values):
    g = np.full((H, W), np.nan)
    g[rows, cols] = values
    return g


def write(path, bands, names=None):
    prof = dict(profile, count=len(bands))
    with rasterio.open(path, "w", **prof) as dst:
        for i, b in enumerate(bands, start=1):
            dst.write(grid(b), i)
            if names is not None:
                dst.set_band_description(i, str(names[i - 1]))


names = [str(s) for s in env.sdms.names]
write(args.out / "pu.tif", [np.ones(N)], ["pu"])
write(args.out / "cost.tif", [cost], ["cost"])
write(args.out / "features.tif", list(h), names)
for name, x in plans.items():
    write(args.out / f"plan_{name}.tif", [x], [name])

with open(args.out / "species.csv", "w") as f:
    f.write("band,species,status,weight,total\n")
    for i in range(S):
        f.write(f"{i + 1},{names[i]},{int(status[i])},{w[i]:g},{float(P[i])!r}\n")

with open(args.out / "scores_python.csv", "w") as f:
    f.write("plan,n_cells,reward,pop_term,cost_share,species_at_target,min_share,seconds\n")
    for name, x in plans.items():
        r, pop, c = reward(x)
        share = (h @ x) / P
        hit = int((share >= t * (1 - 1e-9)).sum())
        vals = ",".join(repr(float(v)) for v in (r, pop, c))
        f.write(f"{name},{int(x.sum())},{vals},{hit},{float(share.min())!r},"
                f"{secs[name]:.2f}\n")
        print(f"{name:10s} cells={int(x.sum())} reward={r:.6f} pop={pop:.6f} cost={c:.6f} "
              f"at_target={hit}/{S} time={secs[name]:.1f}s")

for name in ("captain40", "captain150"):
    assert abs(reward(plans[name])[0] - internal_reward[name]) < 1e-4, name


def git_commit(path):
    try:
        return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return None


manifest = {
    "script": "analyses/01-static-toy/export_problem.py",
    "date": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    "python": sys.version.split()[0],
    "platform": platform.platform(),
    "packages": {p: version(p) for p in ("captain3", "torch", "numpy", "rasterio")},
    "captain_src_commit": git_commit(args.captain_src),
    "data_dir": str(args.data_dir),
    "weights": {"captain40": str(w40), "captain150": str(w150)},
    "captain_internal_reward": internal_reward,
    "problem": {"cells": N, "species": S, "budget_cells": n, "target": t,
                "zero_cost_cells": int((cost == 0).sum()),
                "threat_weights": list(sp.THREAT_WEIGHTS), "captain_seed": sp.SEED},
    "random_seed": args.seed,
    "milp": milp,
    "seconds": secs,
}
(args.out / "manifest.json").write_text(json.dumps(manifest, indent=2))
if milp["solver"]:
    print("MILP:", milp["status"], "gap", milp["final_gap"],
          "best possible reward", milp["best_possible_reward"])
print("wrote", args.out)
