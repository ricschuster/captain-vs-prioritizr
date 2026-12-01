"""Risk-cost frontier of the cost-penalty sweep (06_dynamic_test.md,
"Cost-penalty sweep").

Usage:
    python frontier.py --out DIR EPISODES.csv [EPISODES.csv ...]

Reads one or more `episodes.csv` files from `evaluate.py` and writes, in
DIR:

- `frontier.csv`: one row per policy and evaluation seed with the
  formulation, the penalty multiplier m, the total reward, both weighted
  reward terms, the weighted risk-class count and targets met at step 50.
- `frontier.png`: weighted cost term (x) against weighted extinction-risk
  term (y). Each swept formulation is a line through its grid points,
  labelled with m; other policies (by default `captain*`, `greedy`,
  `random`, `none`) are single points. Dashed diagonals are lines of equal
  total reward, since the total is the sum of the two terms.

Policy names: `BASE@m<value>` is BASE at multiplier m; `rh_rep_hc` and
`rh_loss_hc` without a suffix are m = 1; `rh_loss` is `rh_loss_hc` at
m = 0 (zero penalty is the same problem). If a policy appears in more
than one file, or as both `BASE` and `BASE@m1`, the first wins.

The weighted count at step 50 uses CAPTAIN's risk-class weights for the
extinction-risk reward, [1, 0, -8, -16, -32] for classes 0 to 4 (passed
to `CalcRewardExtRisk` in examples/train_policy.py, line 299); it equals the
telescoped reward term up to a constant (see "Why" in the amendment).
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SWEPT = ("rh_rep_hc", "rh_loss_hc")
RISK_W = np.array([1, 0, -8, -16, -32])


def parse(name: str) -> tuple[str | None, float | None]:
    """Formulation and multiplier of a policy name, or (None, None)."""
    m = re.fullmatch(r"(.+)@m([0-9.eE+-]+)", name)
    if m and m.group(1) in SWEPT:
        return m.group(1), float(m.group(2))
    if name in SWEPT:
        return name, 1.0
    if name == "rh_loss":
        return "rh_loss_hc", 0.0
    return None, None


def load(paths: list[Path]) -> pd.DataFrame:
    frames, seen = [], set()
    for p in paths:
        df = pd.read_csv(p)
        df = df[~df["policy"].isin(seen)]
        seen.update(df["policy"])
        frames.append(df.assign(source=str(p)))
    df = pd.concat(frames, ignore_index=True)
    fm = df["policy"].map(parse)
    df["formulation"] = [f for f, _ in fm]
    df["m"] = [m for _, m in fm]
    # `rh_rep_hc` and `rh_rep_hc@m1` are the same point: keep the first.
    swept = df["formulation"].notna()
    dup = df[swept].duplicated(["formulation", "m", "eval_seed"])
    df = df.drop(dup[dup].index)
    cls = df[[f"risk_threat_{k}_t50" for k in range(5)]].to_numpy()
    df["weighted_count_t50"] = cls @ RISK_W
    cols = ["policy", "formulation", "m", "eval_seed", "total_reward",
            "weighted_extinction_risk", "weighted_cost", "weighted_count_t50",
            "n_species_target_met_t50", "protected_cells", "solution_hash", "source"]
    return df[cols]


def plot(df: pd.DataFrame, points: list[str], path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 6))
    for f, g in df.dropna(subset=["formulation"]).groupby("formulation"):
        g = g.sort_values("m")
        ax.plot(g["weighted_cost"], g["weighted_extinction_risk"], "o-", label=f)
        for _, r in g.iterrows():
            ax.annotate(f"m={r['m']:g}", (r["weighted_cost"], r["weighted_extinction_risk"]),
                        textcoords="offset points", xytext=(4, 4), fontsize=7)
    other = df[df["formulation"].isna()
               & df["policy"].map(lambda p: any(p.startswith(q) for q in points))]
    cap = other[other["policy"].str.startswith("captain")]
    if len(cap):
        ax.scatter(cap["weighted_cost"], cap["weighted_extinction_risk"], marker="x",
                   color="k", label=f"captain (n = {len(cap)})")
    for _, r in other[~other["policy"].str.startswith("captain")].iterrows():
        ax.scatter(r["weighted_cost"], r["weighted_extinction_risk"], marker="s", color="0.4")
        ax.annotate(r["policy"], (r["weighted_cost"], r["weighted_extinction_risk"]),
                    textcoords="offset points", xytext=(4, -10), fontsize=8)
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    for tot in np.arange(np.floor(x0 + y0), np.ceil(x1 + y1) + 1, 1.0):
        xs = np.array([x0, x1])
        ax.plot(xs, tot - xs, ls="--", lw=0.5, color="0.7")
        ax.annotate(f"{tot:g}", (x1, tot - x1), fontsize=6, color="0.5")
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_xlabel("weighted cost term (reward)")
    ax.set_ylabel("weighted extinction-risk term (reward)")
    ax.set_title("Deterministic toy: risk-cost frontier (dashed: equal total)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--points", nargs="*", default=["captain", "greedy", "random", "none"],
                    help="name prefixes of policies drawn as single points")
    ap.add_argument("episodes", nargs="+", type=Path)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    df = load(a.episodes)
    df.to_csv(a.out / "frontier.csv", index=False)
    plot(df, a.points, a.out / "frontier.png")
    sw = df.dropna(subset=["formulation"]).sort_values(["formulation", "m"])
    print(sw[["formulation", "m", "total_reward", "weighted_extinction_risk",
              "weighted_cost", "weighted_count_t50", "n_species_target_met_t50"]]
          .to_string(index=False))


if __name__ == "__main__":
    main()
